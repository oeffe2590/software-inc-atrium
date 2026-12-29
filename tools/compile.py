"""Compile one assembly in an isolated process with the game's Linux Mono runtime."""

import ctypes as c
import os
from pathlib import Path
import sys


DATA = Path(os.environ["SOFTWARE_INC_PATH"]) / "Software Inc_Data"
MANAGED = DATA / "Managed"
MONO = DATA / "MonoBleedingEdge"
REFERENCES = ("Assembly-CSharp", "Assembly-CSharp-firstpass", "UnityEngine.CoreModule",
              "UnityEngine.UI", "UnityEngine.UIModule", "UnityEngine.TextRenderingModule")
Pointer, String, Int, Size = c.c_void_p, c.c_char_p, c.c_int, c.c_size_t
runtime = c.CDLL(str(MONO / "x86_64/libmonobdwgc-2.0.so"), mode=c.RTLD_GLOBAL)


def bind(name, result, *arguments):
    function = getattr(runtime, "mono_" + name)
    function.restype = result
    function.argtypes = arguments
    return function


bind("set_dirs", None, String, String)(bytes(MANAGED), bytes(MONO / "etc"))
bind("set_assemblies_path", None, String)(bytes(MANAGED))
domain = bind("jit_init_version", Pointer, String, String)(b"AtriumBuild", b"v4.0.30319")
if not domain:
    raise RuntimeError("Mono initialization failed")

find_class = bind("class_from_name", Pointer, Pointer, String, String)
find_method = bind("class_get_method_from_name", Pointer, Pointer, String, Int)
object_class = bind("object_get_class", Pointer, Pointer)
array_slot = bind("array_addr_with_size", Pointer, Pointer, Int, Size)
length = bind("array_length", Size, Pointer)
pin = bind("gchandle_new", Int, Pointer, Int)


def assembly(path):
    handle = bind("domain_assembly_open", Pointer, Pointer, String)(domain, bytes(path))
    if not handle:
        raise RuntimeError(f"Cannot load {path}")
    return bind("assembly_get_image", Pointer, Pointer)(handle)


def string(value):
    return bind("string_new", Pointer, Pointer, String)(domain, str(value).encode())


def text(value):
    return bind("string_to_utf8", String, Pointer)(value).decode() if value else ""


def invoke(instance, klass, name, *args):
    method = find_method(klass, name.encode(), len(args))
    if not method:
        raise RuntimeError(f"Missing Mono method {name}")
    error = Pointer()
    result = bind("runtime_invoke", Pointer, Pointer, Pointer, Pointer, Pointer)(
        method, instance, (Pointer * len(args))(*args), c.byref(error))
    if error.value:
        kind = bind("class_get_name", String, Pointer)(object_class(error)).decode()
        raise RuntimeError(f"{name} raised {kind}")
    return result


def strings(items):
    array = bind("array_new", Pointer, Pointer, Pointer, Size)(
        domain, bind("get_string_class", Pointer)(), len(items))
    # Keep compiler inputs alive until this single-build process exits.
    pin(array, 1)
    write = bind("gc_wbarrier_set_arrayref", None, Pointer, Pointer, Pointer)
    for index, value in enumerate(items):
        write(array, array_slot(array, c.sizeof(Pointer), index), string(value))
    return array


def report_errors(errors):
    klass = bind("class_get_element_class", Pointer, Pointer)(object_class(errors))
    size = bind("class_array_element_size", Int, Pointer)(klass)
    field = bind("class_get_field_from_name", Pointer, Pointer, String)(klass, b"errorText")
    if not field:
        raise RuntimeError("Unexpected compiler diagnostics format")
    for index in range(length(errors)):
        address = array_slot(errors, size, index)
        box = bind("value_box", Pointer, Pointer, Pointer, Pointer)(domain, klass, address)
        value = Pointer()
        bind("field_get_value", None, Pointer, Pointer, Pointer)(box, field, c.byref(value))
        print(text(value), file=sys.stderr)
    raise SystemExit(1)


def compile_assembly(name, files):
    references = [MANAGED / (item + ".dll") for item in REFERENCES]
    images = [assembly(path) for path in references]
    klass = next((k for image in images if
                  (k := find_class(image, b"DynamicCSharp.Compiler", b"McsMarshal"))), None)
    if not klass:
        raise RuntimeError("Game compiler unavailable")
    compiler = bind("object_new", Pointer, Pointer, Pointer)(domain, klass)
    pin(compiler, 1)
    invoke(compiler, klass, ".ctor")
    invoke(compiler, klass, "set_OutputDirectory", string(Path.cwd()))
    symbols = c.c_bool(False)
    invoke(compiler, klass, "set_GenerateSymbols", c.addressof(symbols))
    for path in references:
        invoke(compiler, klass, "AddReference", string(path))
    errors = invoke(compiler, klass, "CompileSource", strings([p.name for p in files]),
                    strings([p.read_text(encoding="utf-8") for p in files]), string(name))
    if errors and length(errors):
        report_errors(errors)
    data = invoke(compiler, klass, "get_AssemblyData")
    if not data or length(data) < 1024:
        raise RuntimeError(f"Invalid assembly {name}")
    dll = Path.cwd() / (name + ".dll")
    dll.write_bytes(c.string_at(array_slot(data, 1, 0), length(data)))
    image = assembly(dll)
    if name != "RealRackAulaMotion":
        test = find_class(image, b"", name.encode())
        if not test:
            raise RuntimeError(f"Missing test class {name}")
        print(text(invoke(None, test, "Run")))


if __name__ == "__main__":
    compile_assembly(sys.argv[1], [Path(p) for p in sys.argv[2:]])
