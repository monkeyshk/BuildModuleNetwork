from luaparser import ast, astnodes
from dataclasses import dataclass
from typing import Literal

# Determine whether the page is one of the loadable libraries
# https://www.mediawiki.org/wiki/Extension:Scribunto/Lua_reference_manual#Loadable_libraries
def isLoadableLibrary(name: str) -> bool:
    loadableLibraries = frozenset({
        "bit32",
        "libraryUtil",
        "luabit.bit",
        "luabit.hex",
        "strict",
        "ustring",
    })
    return name in loadableLibraries

def uppercaseFirst(text: str) -> str:
    # Note: str.capitalize() would lowercase the remaining characters.
    return text[:1].upper() + text[1:]

# Convert module import names to standard names
def resolveImportName(name: str) -> str:
    if isLoadableLibrary(name):
        return name

    name = name.replace("Module:", "").replace("module:", "").replace("_", " ")
    return "Module:" + uppercaseFirst(name)

@dataclass
class Import:
    name: str
    import_type: Literal["code"] | Literal["data"]
    members: list[str]

# Checks if node is equal to a chained name
# For example, a.b.c is given as the chainedName argument ["a", "b", "c"]
# AST shape of a.b.c: Index(idx=Name(c), value=Index(idx=Name(b), value=Name(a)))
def chainedNameEqual(node: astnodes.Node, chainedName: list[str]) -> bool:
    chain = chainedName.copy()

    if len(chain) < 1:
        return False

    while len(chain) > 1:
        last_in_chain = chain.pop()
        if not isinstance(node, astnodes.Index) or \
                not isinstance(node.idx, astnodes.Name) or \
                node.idx.id != last_in_chain:
            return False
        node = node.value

    assert len(chain) == 1
    if not isinstance(node, astnodes.Name) or node.id != chain[0]:
        return False

    return True

# Detects for a module's dependencies: module imports and function usages.
# The current version does not handle variable reassignments other than to imported modules.
# It also cannot solve cases where variables go out of scope.
def findImportUsages(source: str) -> list[Import]:
    tree = ast.parse(source)

    imports: dict[str, Import] = {} # List of imported modules
    bindings: dict[str, str] = {} # Maps variable name to module name

    for node in ast.walk(tree):
        node: astnodes.Node = node

        try:

            # Detect require calls

            if isinstance(node, astnodes.Call):
                # Pattern: require(a)
                # AST shape: Call(func=Name(require), args=[String(a)])
                is_require = chainedNameEqual(node.func, ["require"])
                is_loaddata = chainedNameEqual(node.func, ["mw", "loadData"])
                if is_require or is_loaddata:
                    if len(node.args) > 0 and isinstance(node.args[0], astnodes.String):
                        module_name = resolveImportName(node.args[0].raw)
                        if module_name not in imports:
                            imports[module_name] = Import(
                                    name=module_name,
                                    import_type="data" if is_loaddata else "code",
                                    members=[]
                                    )

                # Pattern: loader.require(a, b)
                # AST shape: Call(func=Index(...), args=[String(a), String(b)])
                is_loader_require = chainedNameEqual(node.func, ["loader", "require"]) or \
                        chainedNameEqual(node.func, ["loader", "lazy", "require"])
                is_loader_loaddata = chainedNameEqual(node.func, ["loader", "loadData"]) or \
                        chainedNameEqual(node.func, ["loader", "lazy", "loadData"])
                if is_loader_require or is_loader_loaddata:
                    for arg in node.args:
                        if isinstance(arg, astnodes.String):
                            module_name = resolveImportName(arg.raw)
                            if module_name not in imports:
                                imports[module_name] = Import(
                                        name=module_name,
                                        import_type="data" if is_loader_loaddata else "code",
                                        members=[]
                                        )

            # Detect assignments (assign or local assign)

            if isinstance(node, astnodes.Assign):
                # Pattern: a, b = require(a), require(b)
                # AST shape: Assign(
                #   targets=[Name(a), Name(b)],
                #   values=[
                #     Call(func=Name(require), args=[String(a)]),
                #     Call(func=Name(require), args=[String(b)])
                #   ]
                # )
                for var, call in zip(node.targets, node.values):
                    if isinstance(var, astnodes.Name) and isinstance(call, astnodes.Call):
                        if chainedNameEqual(call.func, ["require"]) or \
                                chainedNameEqual(call.func, ["mw", "loadData"]):
                            if len(call.args) > 0 and isinstance(call.args[0], astnodes.String):
                                module_name = resolveImportName(call.args[0].raw)
                                bindings[var.id] = module_name

                # Pattern: a, b = loader.require(a, b)
                # AST shape: Assign(
                #   targets=[Name(a), Name(b)],
                #   values=[
                #     Call(func=Index(...), args=[String(a), String(b)])
                #   ]
                # )
                if len(node.values) > 0 and isinstance(node.values[0], astnodes.Call):
                    if chainedNameEqual(node.values[0].func, ["loader", "require"]) or \
                            chainedNameEqual(node.values[0].func, ["loader", "lazy", "require"]) or \
                            chainedNameEqual(node.values[0].func, ["loader", "loadData"]) or \
                            chainedNameEqual(node.values[0].func, ["loader", "lazy", "loadData"]):
                        for var, arg in zip(node.targets, node.values[0].args):
                            if isinstance(var, astnodes.Name) and isinstance(arg, astnodes.String):
                                module_name = resolveImportName(arg.raw)
                                bindings[var.id] = module_name

            # Detect member access (dot)

            if isinstance(node, astnodes.Index) and node.notation == astnodes.IndexNotation.DOT:
                # Pattern: require(a).b
                # AST shape: Index(
                #   idx=Name(b),
                #   value=Call(func=Name(require), args=[String(a)])
                # )

                if isinstance(node.idx, astnodes.Name) and isinstance(node.value, astnodes.Call):
                    is_require = chainedNameEqual(node.value.func, ["require"])
                    is_loaddata = chainedNameEqual(node.value.func, ["mw", "loadData"])
                    if is_require or is_loaddata:
                        if len(node.value.args) > 0 and isinstance(node.value.args[0], astnodes.String):
                            module_name = resolveImportName(node.value.args[0].raw)
                            if module_name not in imports:
                                imports[module_name] = Import(
                                        name=module_name,
                                        import_type="data" if is_loaddata else "code",
                                        members=[]
                                        )
                            imports[module_name].members.append(node.idx.id)

                # Pattern: moduleName.member
                # AST shape of a.b.c: Index(idx=Name(c), value=Index(idx=Name(b), value=Name(a)))

                if isinstance(node.value, astnodes.Name) and node.value.id in bindings and \
                        isinstance(node.idx, astnodes.Name):
                            module_name = bindings[node.value.id]
                            module_member = node.idx.id
                            imports[module_name].members.append(module_member)

            # Detect member access (square bracket)

            if isinstance(node, astnodes.Index) and node.notation == astnodes.IndexNotation.SQUARE:
                # Pattern: require(a)[...]
                # AST shape: Index(
                #   idx=...,
                #   value=Call(func=Name(require), args=[String(a)])
                # )

                if isinstance(node.value, astnodes.Call):
                    is_require = chainedNameEqual(node.value.func, ["require"])
                    is_loaddata = chainedNameEqual(node.value.func, ["mw", "loadData"])
                    if is_require or is_loaddata:
                        if len(node.value.args) > 0 and isinstance(node.value.args[0], astnodes.String):
                            module_name = resolveImportName(node.value.args[0].raw)
                            if module_name not in imports:
                                imports[module_name] = Import(
                                        name=module_name,
                                        import_type="data" if is_loaddata else "code",
                                        members=[]
                                        )
                            imports[module_name].members.append("[]")

                # Pattern: moduleName[...]

                if isinstance(node.value, astnodes.Name) and node.value.id in bindings:
                            module_name = bindings[node.value.id]
                            imports[module_name].members.append("[]")

        except:
            print("Failed on node:", node)
            line = node.line
            column = None if node.first_token is None else node.first_token.column
            print(f"Position: {line}:{column}")
            # print(ast.to_pretty_str(node))
            raise

    import_list = [
            Import(
                name=imports[key].name,
                import_type=imports[key].import_type,
                members=sorted(list(set(imports[key].members)))
                )
            for key in sorted(imports.keys())
            ]

    return import_list

if __name__ == "__main__":
    source = "loader.require('hello world')"

    # tree = ast.parse(source)
    # print(ast.to_pretty_str(tree))

    print(findImportUsages(source))
