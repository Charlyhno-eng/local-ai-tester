"""Executed only inside Bubblewrap. No reference answers enter this process."""

import ast
import builtins
import importlib
import json
import resource
import sys

modules = {
    name: importlib.import_module(name)
    for name in (
        "math",
        "collections",
        "itertools",
        "statistics",
        "functools",
        "re",
        "string",
    )
}


def allow_import(name, globals=None, locals=None, fromlist=(), level=0):
    if (
        level
        or name not in modules
        or any(key.startswith("_") for key in fromlist or ())
    ):
        raise ImportError
    return modules[name]


resource.setrlimit(resource.RLIMIT_CPU, (1, 1))
resource.setrlimit(resource.RLIMIT_AS, (96 << 20, 96 << 20))
resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (4, 4))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

allowed = [
    "abs",
    "all",
    "any",
    "bool",
    "chr",
    "dict",
    "divmod",
    "enumerate",
    "filter",
    "float",
    "frozenset",
    "int",
    "isinstance",
    "len",
    "list",
    "map",
    "max",
    "min",
    "ord",
    "pow",
    "range",
    "reversed",
    "round",
    "set",
    "slice",
    "sorted",
    "str",
    "sum",
    "tuple",
    "zip",
    "Exception",
    "ValueError",
    "IndexError",
    "KeyError",
    "TypeError",
    "StopIteration",
    "next",
    "iter",
    "bin",
    "hex",
    "oct",
    "format",
]
safe = {name: getattr(builtins, name) for name in allowed}
safe["__import__"] = allow_import
source, inputs = json.load(sys.stdin)
tree = ast.parse(source)
if not any(isinstance(n, ast.FunctionDef) and n.name == "solve" for n in tree.body):
    sys.exit(2)
for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef):
        sys.exit(2)
    if isinstance(node, ast.ImportFrom) and (node.level or node.module not in modules):
        sys.exit(2)
    if isinstance(node, ast.Import) and any(
        alias.name not in modules for alias in node.names
    ):
        sys.exit(2)
    if isinstance(node, ast.Attribute) and (
        node.attr.startswith("_") or node.attr in ("format", "format_map")
    ):
        sys.exit(2)
    if isinstance(node, ast.Name) and node.id.startswith("__"):
        sys.exit(2)

program = compile(tree, "<solution>", "exec")
results = []
for value in inputs:
    scope = {"__builtins__": safe.copy()}
    exec(program, scope)  # noqa: S102 - isolated runner process only
    results.append(scope["solve"](value))
output = json.dumps(results, allow_nan=False)
if len(output) > 32768:
    sys.exit(3)
print(output)
