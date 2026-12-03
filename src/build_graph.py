# -*- coding: utf-8 -*-

# This script is responsible for building the graph using BFS and determining page types.

from typing import Literal, Optional
import pickle, json, os

from request_page import makePageContentRequest, requestListOfAllPages
from lua_analyzer import findImportUsages

PageType = Literal['code'] | Literal['data'] | Literal['test'] | Literal['library'] | Literal['unidentified']

# Filter to exclude pages from the graph
# This is based on the wiki's convention
# on sandbox modules, documentation pages, etc.
def filterPageName(page: str) -> bool:
    return page.find("Sandbox") < 0 and \
        page.find("sandbox") < 0 and \
        not page.endswith(".json") and \
        not "doc" in page.split("/")

def determinePageType(name: str, currentPageType: Optional[PageType]) -> PageType:
    dataKeywords = ["Data", "Aliases", "Datasheet", "i18n"]
    if any(name.endswith(word) for word in dataKeywords):
        return "data"
    elif name.endswith("testcases"):
        return "test"
    elif currentPageType:
        return currentPageType
    # assign default if not been assigned a type
    return "code"

GraphResult = tuple[dict[str, list[str]], dict[str, PageType]]

def buildDependencyGraph() -> GraphResult:
    # Define a list of starting pages for BFS. In this case, we request all module pages from API
    # and filter it using custom rules
    # 
    # This list can also be self-defined!
    # For example, using just ["Pet"], the BFS will give 88 modules!
    # If there are any pages that are not "dependency-linked" with existing starting pages,
    # append those items to the following list so that they can be BFS-ed
    startFromPages = requestListOfAllPages(828, "Module:")
    startFromPages = list(filter(filterPageName, startFromPages))

    print(f"Number of starting pages: {len(startFromPages)}")

    # Fetch each page content: detect require(), mw.loadData(), loader.require(), and loader.loadData()
    # Using BFS, build dependencies graph
    queue: list[str] = []
    dependenciesGraph: dict[str, list[str]] = {}
    pageTypes: dict[str, PageType] = {}

    for page in startFromPages:
        queue.append(page)

    while len(queue) > 0:
        name = queue.pop(0).strip()
        if not name in dependenciesGraph:
            print("Finding dependencies for", name)

            isLibrary = not name.startswith("Module:")
            if isLibrary:
                print("Is loadable library")
                dependenciesGraph[name] = []
                pageTypes[name] = "library"
                continue

            content = makePageContentRequest(name)
            if not content:
                print("Page not found")
                dependenciesGraph[name] = []
                pageTypes[name] = "unidentified"
                continue

            if name == "Module:Item/ApiData": # don't parse until we fix the problem
                result = []
            else:
                result = findImportUsages(content)
            dependencies = list(filter(lambda dep: filterPageName(dep.name), result))

            dependenciesGraph[name] = list(map(lambda dep: dep.name, dependencies)) # temp
            queue += list(map(lambda dep: dep.name, dependencies))

            print(dependencies)

            # Assign page type to current page
            pageTypes[name] = determinePageType(
                name=name,
                currentPageType=pageTypes[name] if name in pageTypes else None,
            )

            # Assign data page type to all data dependencies
            for dependency in dependencies:
                if dependency.import_type == "data":
                    pageTypes[dependency.name] = "data"

    print(dependenciesGraph)
    print(len(dependenciesGraph))

    return dependenciesGraph, pageTypes

def saveDependencyGraph(graphResult: GraphResult):
    dependenciesGraph, pageTypes = graphResult

    os.makedirs("build", exist_ok=True)

    with open("build/dependencies-graph.json", "w") as f:
        f.write(json.dumps(dependenciesGraph, indent=4))
        f.close()

    with open('build/dependencies-graph.pickle', 'wb') as f:
        pickle.dump(dependenciesGraph, f)

    with open("build/pagetypes.json", "w") as f:
        f.write(json.dumps(pageTypes, indent=4))
        f.close()

    with open('build/pagetypes.pickle', 'wb') as f:
        pickle.dump(pageTypes, f)

if __name__ == "__main__":
    graphResult = buildDependencyGraph()
    saveDependencyGraph(graphResult)
