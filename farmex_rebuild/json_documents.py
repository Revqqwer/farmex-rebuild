"""Strict parsing for owned, versioned JSON documents."""
import json


def load_unique_json(text, document_name):
    def unique_fields(pairs):
        fields = {}
        for key, value in pairs:
            if key in fields:
                raise ValueError(document_name + ' alanı birden fazla kez tanımlanmış: ' + key)
            fields[key] = value
        return fields

    return json.loads(text, object_pairs_hook=unique_fields)
