# -*- coding: utf-8 -*-

# This script is responsible for building the graph visualization

from pyvis.network import Network
import networkx as nx
import json, os, shutil

from build_dependencies import Module, ModuleDependencies, PageType

def loadModuleDependencies() -> ModuleDependencies:
    with open('build/module-dependencies.json', 'r') as f:
        data = json.load(f)
        moduleDependencies: ModuleDependencies = { name: Module(**module) for name, module in data.items() }

    return moduleDependencies

def findAllFunctions(moduleDependencies: ModuleDependencies) -> list[tuple[str, str]]:
    functions: set[tuple[str, str]] = set()
    for parent in moduleDependencies.values():
        for module, fnlist in parent.imports.items():
            for function in fnlist:
                functions.add((module, function))
    return sorted(list(functions))

def findModuleFunctionImports(moduleDependencies: ModuleDependencies) -> dict[str, list[tuple[str, str]]]:
    result: dict[str, list[tuple[str, str]]] = { name: [] for name in moduleDependencies.keys() }
    for parent_name, parent_module in moduleDependencies.items():
        for child_name, functions in parent_module.imports.items():
            result[parent_name].extend([(child_name, function) for function in functions])
    return result

def findModuleFunctions(moduleDependencies: ModuleDependencies, allFunctions: list[tuple[str, str]]) -> dict[str, list[tuple[str, str]]]:
    result: dict[str, list[tuple[str, str]]] = { name: [] for name in moduleDependencies.keys() }
    for module, function in allFunctions:
        result[module].append((module, function))
    return result

def pageTypeInfo(pagetype: PageType) -> tuple[int, str]:
    group = (
            1 if pagetype == "code" else
            2 if pagetype == "data" else
            3 if pagetype == "test" else
            4 if pagetype == "library" else
            5 if pagetype == "unidentified" else
            -1
            )
    typename = (
            "Code" if pagetype == "code" else
            "Data" if pagetype == "data" else
            "Test" if pagetype == "test" else
            "Library" if pagetype == "library" else
            "Unidentified" if pagetype == "unidentified" else
            ""
            )
    return group, typename

def buildPyvisGraph():
    moduleDependencies = loadModuleDependencies()

    functionGroup = 600
    allFunctions = findAllFunctions(moduleDependencies)
    moduleFunctionImports = findModuleFunctionImports(moduleDependencies)
    moduleFunctions = findModuleFunctions(moduleDependencies, allFunctions)

    # Build the graph

    dag = nx.DiGraph() # initialize the graph

    # Add module nodes

    for name, module in moduleDependencies.items():
        group, typename = pageTypeInfo(module.type)
        tooltip = name
        tooltip += "\nType: " + typename
        dag.add_node(name,
                     label=name.replace("Module:", ""),
                     title=tooltip,
                     group=group,
                     )

    # Add function nodes

    for module, function in allFunctions:
        identifier = f"{module}.{function}"
        typename = "Function"
        tooltip = identifier
        tooltip += "\nType: " + typename
        dag.add_node(identifier,
                     label=identifier.replace("Module:", ""),
                     title=tooltip,
                     group=functionGroup,
                     )

    # Add edges based on USES relation (module to external function)

    for parent_name, functions in moduleFunctionImports.items():
        for module, function in functions:
            identifier = f"{module}.{function}"
            dag.add_edge(parent_name, identifier)

    # Add to tooltip and resize based on outdegree and indegree

    indegree = dag.in_degree()
    outdegree = dag.out_degree()
    for node, attrs in dag.nodes(data=True):
        if attrs["group"] == functionGroup:
            attrs["title"] += f"\nUsed By Modules (Indegree): {indegree[node]}"
            attrs["value"] = indegree[node]
        else:
            attrs["title"] += f"\nUses Functions (Outdegree): {outdegree[node]}"
            numIndegreeSources = len(moduleFunctions[node])
            indegreeSum = sum(indegree[f"{module}.{function}"] for module, function in moduleFunctions[node])
            attrs["title"] += f"\nWeighted Fan-in (Sum of Indegrees of {numIndegreeSources} Functions): {indegreeSum}"
            attrs["value"] = indegreeSum

    # Copy to second graph and add edges from functions to their originating modules

    dag2 = dag.copy()
    for _, functions in moduleFunctions.items():
        for module, function in functions:
            identifier = f"{module}.{function}"
            dag2.add_edge(identifier, module, weight=0.1)

    # Delete unconnected (module) nodes

    unconnectedNodes = []
    for node in dag:
        if indegree[node] == 0 and outdegree[node] == 0:
            unconnectedNodes.append(node)
    for node in unconnectedNodes:
        dag.remove_node(node)
    print(f"Removed {len(unconnectedNodes)} unconnected nodes from dag")

    indegree2 = dag2.in_degree()
    outdegree2 = dag2.out_degree()
    unconnectedNodes2 = []
    for node in dag2:
        if indegree2[node] == 0 and outdegree2[node] == 0:
            unconnectedNodes2.append(node)
    for node in unconnectedNodes2:
        dag2.remove_node(node)
    print(f"Removed {len(unconnectedNodes2)} unconnected nodes from dag2")

    print("Final size:")
    print(f"dag: {dag.number_of_nodes()} nodes, {dag.number_of_edges()} edges")
    print(f"dag2: {dag2.number_of_nodes()} nodes, {dag2.number_of_edges()} edges")

    return dag, dag2

def moveLibToCorrectLocation():
    # Since pyvis generates a "lib" folder for its JS/CSS dependencies in the same directory as the script is run,
    # we need to move it to the correct location in "docs"
    if os.path.exists('lib'):
        if os.path.exists('docs/lib'):
            shutil.rmtree('docs/lib')
        shutil.move('lib', 'docs/lib')

def saveFunctionNetwork(dag: nx.DiGraph, name: str):
    net = Network(
        height="750px", width="100%", bgcolor="#222222", font_color="white",
        directed=True, neighborhood_highlight=True, select_menu=True, filter_menu=True,
    )
    net.barnes_hut(gravity=-5000, central_gravity=7, spring_length=200, spring_strength=0.05, damping=0.35)

    net.from_nx(dag)
    net.show_buttons()
    net.toggle_physics(True)

    net.show(f'docs/{name}.html', notebook=False)

    moveLibToCorrectLocation()

if __name__ == "__main__":
    dag, dag2 = buildPyvisGraph()
    saveFunctionNetwork(dag, name="function")
    saveFunctionNetwork(dag2, name="function2")
