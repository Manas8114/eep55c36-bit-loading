"""Read DICHASUS TFRecord Examples and float32/float64 TensorProto values."""
import struct
from pathlib import Path
import google_crc32c
import numpy as np


def varint(data, pos):
    value = shift = 0
    while True:
        byte = data[pos]; pos += 1
        value |= (byte & 0x7f) << shift
        if byte < 0x80:
            return value, pos
        shift += 7


def fields(data):
    pos = 0
    while pos < len(data):
        tag, pos = varint(data, pos); number, wire = tag >> 3, tag & 7
        if wire == 0: value, pos = varint(data, pos)
        elif wire == 1: value, pos = data[pos:pos+8], pos+8
        elif wire == 2:
            size, pos = varint(data, pos); value, pos = data[pos:pos+size], pos+size
        elif wire == 5: value, pos = data[pos:pos+4], pos+4
        else: raise ValueError(f"unsupported protobuf wire type {wire}")
        yield number, wire, value


def tensor_shape(data):
    dims=[]
    for f,w,v in fields(data):
        if f == 2 and w == 2:
            for df,dw,dv in fields(v):
                if df == 1 and dw == 0: dims.append(int(dv))
    return tuple(dims)


def parse_tensor(data):
    dtype=None; shape=(); content=None; float_values=[]; double_values=[]
    for f,w,v in fields(data):
        if f == 1 and w == 0: dtype=v
        elif f == 2 and w == 2: shape=tensor_shape(v)
        elif f == 4 and w == 2: content=v
        elif f == 5 and w == 5: float_values.append(struct.unpack('<f',v)[0])
        elif f == 6 and w == 1: double_values.append(struct.unpack('<d',v)[0])
        elif f == 5 and w == 2: float_values.extend(np.frombuffer(v,dtype='<f4').tolist())
        elif f == 6 and w == 2: double_values.extend(np.frombuffer(v,dtype='<f8').tolist())
    if content is not None:
        dt={1:'<f4',2:'<f8'}.get(dtype)
        if dt is None: raise ValueError(f"unsupported TensorProto dtype {dtype}")
        arr=np.frombuffer(content,dtype=dt).copy()
    elif dtype == 1: arr=np.asarray(float_values,dtype=np.float32)
    elif dtype == 2: arr=np.asarray(double_values,dtype=np.float64)
    else: raise ValueError(f"unsupported TensorProto dtype {dtype}")
    if shape and int(np.prod(shape)) == arr.size: arr=arr.reshape(shape)
    return arr


def parse_example(data):
    result={}
    for f,w,features in fields(data):
        if f != 1 or w != 2: continue
        for mf,mw,entry in fields(features):
            if mf != 1 or mw != 2: continue
            key=feature=None
            for ef,ew,ev in fields(entry):
                if ef == 1 and ew == 2: key=ev.decode()
                elif ef == 2 and ew == 2: feature=ev
            if key is None or feature is None: continue
            for ff,fw,fv in fields(feature):
                if fw != 2: continue
                if ff == 1:
                    result[key]=next((v for x,y,v in fields(fv) if x==1 and y==2),None)
                elif ff == 2:
                    vals=[]
                    for x,y,v in fields(fv):
                        if x==1 and y==2: vals.extend(np.frombuffer(v,dtype='<f4').tolist())
                        elif x==1 and y==5: vals.append(struct.unpack('<f',v)[0])
                    result[key]=vals
                elif ff == 3:
                    result[key]=[v for x,y,v in fields(fv) if x==1 and y==0]
    return result


def iter_records(path):
    count=0
    with Path(path).open('rb') as f:
        while True:
            lb=f.read(8)
            if not lb: return
            if len(lb)!=8: raise ValueError(f"truncated record length at record {count}")
            n=struct.unpack('<Q',lb)[0]; lc=f.read(4); payload=f.read(n); pc=f.read(4)
            if len(lc)!=4 or len(payload)!=n or len(pc)!=4: raise ValueError(f"truncated record {count}")
            def masked(buf):
                crc=google_crc32c.value(buf)
                return (((crc>>15)|(crc<<17))+0xA282EAD8)&0xffffffff
            if struct.unpack('<I',lc)[0]!=masked(lb): raise ValueError(f"length CRC error record {count}")
            if struct.unpack('<I',pc)[0]!=masked(payload): raise ValueError(f"payload CRC error record {count}")
            yield parse_example(payload); count+=1
