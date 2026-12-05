# -*- coding: utf-8 -*-

# This script is responsible for building the graph using BFS and determining page types.

from dataclasses import dataclass, asdict
from typing import Literal, Optional
import json, os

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

@dataclass
class Module:
    type: PageType
    imports: dict[str, list[str]]

ModuleDependencies = dict[str, Module]

def buildModuleDependencies() -> ModuleDependencies:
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
    dependencyInfo: dict[str, dict[str, list[str]]] = {}
    pageTypes: dict[str, PageType] = {}

    for page in startFromPages:
        queue.append(page)

    while len(queue) > 0:
        name = queue.pop(0).strip()
        if not name in dependencyInfo:
            print("Finding dependencies for", name)

            isLibrary = not name.startswith("Module:")
            if isLibrary:
                print("Is loadable library")
                dependencyInfo[name] = {}
                pageTypes[name] = "library"
                continue

            content = makePageContentRequest(name)
            if not content:
                print("Page not found")
                dependencyInfo[name] = {}
                pageTypes[name] = "unidentified"
                continue

            if name == "Module:Item/ApiData": # don't parse until we fix the problem
                result = []
            else:
                result = findImportUsages(content)
            imports = list(filter(lambda dep: filterPageName(dep.name), result))

            dependencyInfo[name] = { imp.name : imp.members for imp in imports }
            print(dependencyInfo[name])

            # Add found dependencies to queue
            queue += list(map(lambda dep: dep.name, imports))

            # Assign page type to current page
            pageTypes[name] = determinePageType(
                name=name,
                currentPageType=pageTypes[name] if name in pageTypes else None,
            )

            # Assign data page type to all data dependencies
            for dependency in imports:
                if dependency.import_type == "data":
                    pageTypes[dependency.name] = "data"

    print(dependencyInfo)
    print(len(dependencyInfo))

    return {
        name: Module(type=pageTypes[name], imports=imports)
        for name, imports in dependencyInfo.items()
    }

def saveModuleDependencies(moduleDependencies: ModuleDependencies):
    os.makedirs("build", exist_ok=True)

    with open("build/module-dependencies.json", "w") as f:
        f.write(json.dumps({
            name: asdict(module)
            for name, module in moduleDependencies.items()
        }, indent=4))
        f.close()

if __name__ == "__main__":
    moduleDependencies = buildModuleDependencies()
    saveModuleDependencies(moduleDependencies)
