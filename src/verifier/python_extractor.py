"""Extract function signatures and source from Python files."""
import ast
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ExtractedFunction:
    name: str
    params: list[str]
    source: str
    module: object  # loaded module


def extract_functions(filepath: str) -> dict[str, ExtractedFunction]:
    """Extract all top-level functions from a Python file."""
    path = Path(filepath)
    source = path.read_text()
    tree = ast.parse(source)
    
    # Load the module so we can call functions
    spec = importlib.util.spec_from_file_location("_target", filepath)
    module = importlib.util.module_from_spec(spec)
    sys.modules["_target"] = module
    spec.loader.exec_module(module)
    
    functions = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            params = [arg.arg for arg in node.args.args]
            fn_source = ast.get_source_segment(source, node) or ""
            functions[node.name] = ExtractedFunction(
                name=node.name,
                params=params,
                source=fn_source,
                module=module,
            )
    
    return functions
