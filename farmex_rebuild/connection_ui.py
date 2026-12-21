import concurrent.futures
import tkinter as tk
from tkinter import ttk
from game_provider import ReadOnlyGameProvider, Observation, find_game_processes, ProcessDiscoveryError
from native_ipc import NativeVitalsProvider

try:
    import farmex_auth_client
except Exception:  # cryptography yoksa sayfa yine açılır; lisans denemesi durum 5 döner
    farmex_auth_client = None

try:
    import damon_session
except Exception:
    damon_session = None

_LICENSE_STATUS_MESSAGES = {
    1: 'Kullanici Adi Bos',
    2: 'Sifre Bos',
    3: 'Kullanici Adi Desteklenmeyen Karakterler',
    4: 'Sifre Desteklenmeyen Karakterler',
    5: 'Baglanti Hatasi',
    6: 'Kullanici Bulunamadi',
    7: 'Sifre Hatali',
    8: 'Hesabinizda Sure Kalmadi',
    0x0C: 'Giris Basarili',
}


def _license_status_message(status):
    if farmex_auth_client is not None:
        return farmex_auth_client.STATUS_MESSAGES.get(status, 'Bilinmeyen Hata')
    return _LICENSE_STATUS_MESSAGES.get(status, 'Bilinmeyen Hata')


class ConnectionPage:
    def __init__(self, frame, status):
        self.frame, self.status = frame, status
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.pending_mode = None
        self.license_pending = None
        self.license_auth_result = None
        self.license_session_key = None
        self.damon_pending = None
        self.damon_session_obj = None
        ttk.Label(frame, text='Lisans girişi (kendi hesabınız)', padding=10).pack(anchor='w')
        license_form = ttk.Frame(frame)
        license_form.pack(anchor='w', padx=10, pady=5)
        ttk.Label(license_form, text='Kullanıcı adı:').pack(side='left')
        self.license_user = tk.StringVar()
        ttk.Entry(license_form, textvariable=self.license_user, width=24).pack(side='left', padx=5)
        ttk.Label(license_form, text='Şifre:').pack(side='left')
        self.license_password = tk.StringVar()
        ttk.Entry(license_form, textvariable=self.license_password, width=24,
                  show='*').pack(side='left', padx=5)
        self.license_button = ttk.Button(frame, text='Lisans ile giriş yap',
                                         command=self.license_login)
        self.license_button.pack(side='left', anchor='w', padx=10, pady=5)
        self.damon_button = ttk.Button(frame, text='Damon oturumu kur',
                                       command=self.damon_login)
        self.damon_button.pack(side='left', anchor='w', padx=5, pady=5)
        ttk.Label(frame, text='Şifre yalnız bu denemede kullanılır; deneme sonunda alan temizlenir '
                              've oturum anahtarı ekranda gösterilmez.',
                  wraplength=950, padding=10).pack(anchor='w')
        self.license_result = tk.StringVar(value='Lisans girişi bekleniyor.')
        ttk.Label(frame, textvariable=self.license_result, wraplength=950,
                  padding=10).pack(anchor='w')
        ttk.Label(frame, text='Mevcut oyun oturumunu kontrol et', padding=10).pack(anchor='w')
        ttk.Label(frame, text='Bu kontrol yalnız HP/MP okumayı dener. Oyun eylemleri henüz etkin değildir.',
                  padding=10, wraplength=950).pack(anchor='w')
        self.profile = tk.StringVar(value='us')
        self.select = ttk.Combobox(frame, values=['us', 'steam'], textvariable=self.profile,
                                   state='readonly', width=12)
        self.select.pack(anchor='w', padx=10)
        self.mode = tk.StringVar(value='external')
        ttk.Radiobutton(frame, text='Oyun sürecinden salt okuma', variable=self.mode,
                        value='external').pack(anchor='w', padx=10)
        ttk.Radiobutton(frame, text='Hazır yayıncıdan HP/MP al', variable=self.mode,
                        value='native').pack(anchor='w', padx=10)
        binding = ttk.Frame(frame)
        binding.pack(anchor='w', padx=10, pady=5)
        self.publisher_pid = tk.StringVar()
        self.publisher_nonce = tk.StringVar()
        self.fixture = tk.BooleanVar(value=False)
        ttk.Label(binding, text='Yayıncı PID:').pack(side='left')
        ttk.Entry(binding, textvariable=self.publisher_pid, width=10).pack(side='left', padx=5)
        ttk.Label(binding, text='Oturum değeri:').pack(side='left')
        ttk.Entry(binding, textvariable=self.publisher_nonce, width=36).pack(side='left', padx=5)
        ttk.Checkbutton(frame, text='Kendi test yayıncımız (sentetik veri)', variable=self.fixture
                        ).pack(anchor='w', padx=10)
        ttk.Label(frame, text='Hazır yayıncı seçeneği oyunu veya yayıncıyı başlatmaz. '
                  'PID ve oturum değeri yayıncı testinden alınır; oyun bağlantısı henüz doğrulanmadı.',
                  wraplength=950, padding=10).pack(anchor='w')
        self.button = ttk.Button(frame, text='Oturumu kontrol et', command=self.check)
        self.button.pack(anchor='w', padx=10, pady=10)
        self.result = tk.StringVar(value='Kontrol bekleniyor.')
        ttk.Label(frame, textvariable=self.result, wraplength=950, padding=10).pack(anchor='w')

    def check(self):
        if self.pending is not None:
            return
        if self.mode.get() == 'native':
            try:
                provider = NativeVitalsProvider(int(self.publisher_pid.get()), self.publisher_nonce.get(),
                          profile=self.profile.get(), source_kind=1 if self.fixture.get() else 2)
            except ValueError as error:
                self.result.set('Yayıncı ayarları geçersiz: ' + str(error))
                return
            target_pid = provider.pid
        else:
            provider = ReadOnlyGameProvider(profile=self.profile.get())
            target_pid = None
        def observe():
            if target_pid is not None:
                return provider.observe(target_pid)
            try:candidates = find_game_processes()
            except ProcessDiscoveryError as error:
                return Observation('unavailable',error='Süreç listesi alınamadı: '+str(error),
                    failed_operation=error.failed_operation,error_code=error.winerror)
            if not candidates:
                return Observation('unavailable', error='Bu oturumdan oyun süreci görülemiyor')
            if len(candidates) != 1:
                return Observation('unavailable', error='Birden fazla oyun oturumu bulundu; tek oturum gerekli')
            return provider.observe(candidates[0])
        self.button.state(['disabled'])
        self.pending_mode = self.mode.get()
        self.result.set('Mevcut oturum kontrol ediliyor…')
        self.pending = self.executor.submit(observe)
        self.frame.after(100, self.poll)

    def _license_login_call(self, user_id, password):
        if farmex_auth_client is None:
            return None
        return farmex_auth_client.login(user_id, password)

    def _damon_login_call(self, user_id, password):
        if damon_session is None:
            return (None, 5, b"")
        return damon_session.establish_session(user_id, password)

    def damon_login(self):
        if getattr(self, 'damon_pending', None) is not None:
            return
        user_id = self.license_user.get().strip()
        password = self.license_password.get()
        self.damon_button.state(['disabled'])
        self.license_result.set('Damon oturumu kuruluyor…')
        self.damon_pending = self.executor.submit(
            self._damon_login_call, user_id, password)
        self.frame.after(100, self.damon_poll)

    def damon_poll(self):
        if not self.damon_pending.done():
            self.frame.after(100, self.damon_poll)
            return
        try:
            session, status, hb_payload = self.damon_pending.result()
            if session is not None and status == 0x0C:
                self.damon_session_obj = session
                self.license_result.set(
                    'Damon oturumu hazır (heartbeat yükü %d bayt)' % len(hb_payload))
                self.status.set('Damon oturumu hazır')
            else:
                self.damon_session_obj = None
                message = _license_status_message(status)
                self.license_result.set('Durum %s: %s' % (status, message))
                self.status.set('Damon oturumu kurulamadı')
        except Exception as error:
            self.damon_session_obj = None
            self.license_result.set('Damon oturumu tamamlanamadı: ' + str(error))
            self.status.set('Damon oturumu tamamlanamadı')
        finally:
            self.damon_pending = None
            self.license_password.set('')
            self.damon_button.state(['!disabled'])

    def license_login(self):
        if getattr(self, 'license_pending', None) is not None:
            return
        user_id = self.license_user.get().strip()
        password = self.license_password.get()
        self.license_button.state(['disabled'])
        self.license_result.set('Lisans sunucusuna bağlanılıyor…')
        self.license_pending = self.executor.submit(
            self._license_login_call, user_id, password)
        self.frame.after(100, self.license_poll)

    def license_poll(self):
        if not self.license_pending.done():
            self.frame.after(100, self.license_poll)
            return
        try:
            result = self.license_pending.result()
            status = getattr(result, 'status', 5) if result is not None else 5
            message = _license_status_message(status)
            if status == 0x0C:
                self.license_auth_result = result
                self.license_session_key = getattr(result, 'session_key', None)
                text = 'Durum %s: %s' % (status, message)
                if getattr(result, 'field_dword', None) is not None:
                    text += '\nAlan(dword)=%s Alan(word)=%s' % (
                        result.field_dword, result.field_word)
                self.status.set('Lisans oturumu hazır')
            else:
                self.license_auth_result = None
                self.license_session_key = None
                text = 'Durum %s: %s' % (status, message)
                if getattr(result, 'error_byte', None) is not None:
                    text += ' (hata bayti: 0x%02X)' % result.error_byte
                self.status.set('Lisans girişi başarısız')
            self.license_result.set(text)
        except Exception as error:
            self.license_auth_result = None
            self.license_session_key = None
            self.license_result.set('Lisans girişi tamamlanamadı: ' + str(error))
            self.status.set('Lisans girişi tamamlanamadı')
        finally:
            self.license_pending = None
            self.license_password.set('')
            self.license_button.state(['!disabled'])

    def poll(self):
        if not self.pending.done():
            self.frame.after(100, self.poll)
            return
        try:
            observation = self.pending.result()
            if observation.status in ('candidate', 'candidate_unverified', 'fixture_candidate'):
                fields = observation.fields
                text = 'HP: {hp}/{hp_max} • MP: {mp}/{mp_max}\n'.format(**fields)
                if observation.status == 'fixture_candidate':
                    text += 'Kendi test yayıncımızdan sentetik veri; gerçek oyun okuması değildir.'
                    self.status.set('Test yayıncısı • Sentetik HP/MP')
                else:
                    text += 'Okuma bağımsız olarak doğrulanmayı bekliyor.'
                    self.status.set('HP/MP adayı • Canlı doğrulama bekliyor')
            elif self.pending_mode == 'native':
                text = 'Yayıncı verisi kabul edilmedi (%s).\n%s' % (observation.status, observation.error)
                self.status.set('Yayıncı kontrolü • Veri alınamadı')
            elif observation.pid:
                verified = getattr(observation,'disk_identity_verified',False) is True
                text = ('Kayıtlı oyun dosyası eşleşti; canlı veri alınamadı.\n' if verified
                        else 'Oyun oturumu bulundu; kayıtlı dosya sürümü doğrulanmadı. Canlı veri alınamadı.\n') + observation.error
                self.status.set('Oyun dosyası eşleşti • Canlı veri yok' if verified else 'Oturum bulundu • Canlı veri yok')
            else:
                text = observation.error
                self.status.set('Oturum kontrolü: ' + observation.error)
            self.result.set(text)
        except Exception as error:
            self.result.set('Oturum kontrolü tamamlanamadı: ' + str(error))
        finally:
            self.pending = None
            self.pending_mode = None
            self.button.state(['!disabled'])

    def close(self):
        self.executor.shutdown(wait=False)
