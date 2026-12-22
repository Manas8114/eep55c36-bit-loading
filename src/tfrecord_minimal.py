"""Minimal uncompressed TFRecord + protobuf-wire reader for DICHASUS examples."""
import struct
from pathlib import Path

import google_crc32c


def _varint(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7


def _fields(data):
    pos = 0
    while pos < len(data):
        tag, pos = _varint(data, pos)
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            value, pos = _varint(data, pos)
        elif wire == 1:
            value, pos = data[pos:pos + 8], pos + 8
        elif wire == 2:
            length, pos = _varint(data, pos)
            value, pos = data[pos:pos + length], pos + length
        elif wire == 5:
            value, pos = data[pos:pos + 4], pos + 4
        else:
            raise ValueError(f"unsupported protobuf wire type {wire}")
        yield field, wire, value


def _tensor_shape(data):
    shape = []
    for field, wire, value in _fields(data):
        if field == 2 and wire == 2:
            for subfield, subwire, size in _fields(value):
                if subfield == 1 and subwire == 0:
                    shape.append(int(size))
    return tuple(shape)


def parse_tensor(data):
    dtype, shape, content = None, (), None
    for field, wire, value in _fields(data):
        if field == 1 and wire == 0:
            dtype = value
        elif field == 2 and wire == 2:
            shape = _tensor_shape(value)
        elif field == 4 and wire == 2:
            content = value
    if dtype != 1 or content is None:
        raise ValueError(f"expected float32 TensorProto content, got dtype={dtype}")
    import numpy as np
    result = np.frombuffer(content, dtype="<f4")
    if shape and result.size == int(np.prod(shape)):
        result = result.reshape(shape)
    return result.copy()


def parse_example(data):
    features = {}
    for field, wire, feature_map in _fields(data):
        if field != 1 or wire != 2:
            continue
        for map_field, map_wire, entry in _fields(feature_map):
            if map_field != 1 or map_wire != 2:
                continue
            key = None
            feature = None
            for entry_field, entry_wire, entry_value in _fields(entry):
                if entry_field == 1 and entry_wire == 2:
                    key = entry_value.decode("utf-8")
                elif entry_field == 2 and entry_wire == 2:
                    feature = entry_value
            if key is None or feature is None:
                continue
            for feature_field, feature_wire, feature_value in _fields(feature):
                if feature_wire == 2 and feature_field == 1:
                    byte_values = [value for f, w, value in _fields(feature_value)
                                   if f == 1 and w == 2]
                    if byte_values:
                        features[key] = byte_values[0]
                elif feature_wire == 2 and feature_field == 2:
                    pass
                elif feature_wire == 2 and feature_field == 3:
                    pass
    return features


def iter_tfrecord(path, verify_crc=True):
    with Path(path).open("rb") as stream:
        while True:
            length_bytes = stream.read(8)
            if not length_bytes:
                return
            if len(length_bytes) != 8:
                raise ValueError("truncated TFRecord length")
            length = struct.unpack("<Q", length_bytes)[0]
            length_crc, payload = stream.read(4), stream.read(length)
            payload_crc = stream.read(4)
            if len(payload) != length or len(payload_crc) != 4:
                raise ValueError("truncated TFRecord payload")
            if verify_crc:
                def masked_crc(data):
                    crc = google_crc32c.value(data)
                    return (((crc >> 15) | (crc << 17)) + 0xA282EAD8) & 0xFFFFFFFF
                if struct.unpack("<I", length_crc)[0] != masked_crc(length_bytes):
                    raise ValueError("TFRecord length CRC mismatch")
                if struct.unpack("<I", payload_crc)[0] != masked_crc(payload):
                    raise ValueError("TFRecord payload CRC mismatch")
            yield parse_example(payload)
