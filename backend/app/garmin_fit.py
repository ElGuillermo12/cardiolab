"""Descodifica el FIT amb el perfil oficial i conserva la definició de cada fila."""

import json
from collections import defaultdict
from datetime import datetime
from math import isfinite

from garmin_fit_sdk import Decoder, Stream, fit
from garmin_fit_sdk.profile import Profile

SDK_VERSION = "21.223.0"


class DefinedDecoder(Decoder):
    # El listener públic de missatges no indica quina definició local s'ha usat.
    # Amb SDK 21.223.0, observar la capçalera sense consumir-la conserva el CRC.
    def _Decoder__decode_message(self):
        local = self._stream.peek_byte() & fit.LOCAL_MESG_NUM_MASK
        self.definition = self._local_mesg_defs[local]
        super()._Decoder__decode_message()


def json_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, bytes, bytearray)):
        return [json_value(item) for item in value]
    if isinstance(value, float) and not isfinite(value):
        return None
    return value


def field_info(number, profile, definition=None):
    info = {"id": number, "unit": None}
    if definition is not None:
        info.update(definition)
    if profile:
        info["unit"] = profile.get("units") or None
        info["type"] = profile.get("type")
        if info["type"] == "date_time":
            info["unit"] = "data i hora UTC"
        elif info["type"] == "local_date_time":
            info["unit"] = "s locals des de l’època FIT"
        for key in ("scale", "offset", "bits"):
            if key in profile:
                info[key] = profile[key]
    return info


def decode_fit(content):
    if not Decoder(Stream.from_byte_array(bytearray(content))).check_integrity():
        raise ValueError("CRC FIT no vàlid")
    raw_decoder = Decoder(Stream.from_byte_array(bytearray(content)))
    raw_messages, errors = raw_decoder.read(
        apply_scale_and_offset=False,
        convert_datetimes_to_dates=False,
        convert_types_to_strings=False,
        expand_sub_fields=False,
        expand_components=False,
        merge_heart_rates=False,
    )
    if errors:
        raise ValueError("FIT original no descodificable")

    decoder = DefinedDecoder(Stream.from_byte_array(bytearray(content)))
    groups = {}
    counts = defaultdict(int)
    definition_ids = {}

    def capture(number, message):
        profile = Profile["messages"].get(number, {})
        name = profile.get("name", str(number))
        profile_fields = profile.get("fields", {})
        named = {field["name"]: (code, field) for code, field in profile_fields.items()}
        for code, field in profile_fields.items():
            named.update({sub["name"]: (code, sub) for sub in field.get("sub_fields", [])})
        group = groups.setdefault(str(number), {
            "id": number, "name": name, "fields": {}, "definitions": {}, "rows": [],
        })
        declared = {}
        for definition in decoder.definition["field_definitions"]:
            code = definition["field_id"]
            field = profile_fields.get(code)
            key = field["name"] if field else code
            declared[key] = field_info(code, field, definition)

        key = decoder.definition["messages_key"]
        raw = raw_messages[key][counts[number]]
        counts[number] += 1
        values = {**dict.fromkeys(declared), **message}
        originals = {**dict.fromkeys(declared), **raw}
        derived = []
        for field in values.keys() - declared.keys():
            code, identified = named.get(field, (None, None))
            declared[field] = field_info(code, identified)
            derived.append(str(field))
        group["fields"].update(json_value(declared))
        definition_key = (number, tuple(tuple(item.items()) for item in decoder.definition["field_definitions"]),
                          json.dumps(decoder.definition.get("developer_field_defs", []), sort_keys=True))
        if definition_key not in definition_ids:
            index = str(len(group["definitions"]))
            definition_ids[definition_key] = index
            group["definitions"][index] = {
                "fields": json_value(decoder.definition["field_definitions"]),
                "developer_fields": json_value(decoder.definition.get("developer_field_defs", [])),
            }
        group["rows"].append({
            "definition": definition_ids[definition_key],
            "values": json_value(values),
            "raw": json_value(originals),
            "derived": sorted(derived),
        })

    _, errors = decoder.read(merge_heart_rates=False, mesg_listener=capture)
    if errors:
        raise ValueError("FIT no descodificable")
    return {"sdk_version": SDK_VERSION, "messages": groups}
