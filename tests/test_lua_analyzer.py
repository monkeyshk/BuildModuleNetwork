import unittest

from src.lua_analyzer import findImportUsages, Import

foobar_code = [
    Import(name="Module:Bar", import_type="code", members=[]),
    Import(name="Module:Foo", import_type="code", members=[]),
]
foobar_data = [
    Import(name="Module:Bar", import_type="data", members=[]),
    Import(name="Module:Foo", import_type="data", members=[]),
]
foobar_code_abc = [
    Import(name="Module:Bar", import_type="code", members=["b"]),
    Import(name="Module:Foo", import_type="code", members=["a", "c"]),
]
foobar_data_abc = [
    Import(name="Module:Bar", import_type="data", members=["b"]),
    Import(name="Module:Foo", import_type="data", members=["a", "c"]),
]

class TestFindImportUsages(unittest.TestCase):

    def test_require(self):
        source = "require('module:foo') require('module:bar')"
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code)

    def test_require_binding(self):
        source = """local foo, bar =
    require('module:foo'), require('module:bar')
foo.c() bar.b() foo.a()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code_abc)

    def test_require_immediate_access(self):
        source = """local c, b, a =
    require('module:foo').c, require('module:bar').b, require('module:foo').a
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code_abc)

    def test_loaddata(self):
        source = "mw.loadData('module:foo') mw.loadData('module:bar')"
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data)

    def test_loaddata_binding(self):
        source = """local foo, bar =
    mw.loadData('module:foo'), mw.loadData('module:bar')
foo.c() bar.b() foo.a()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data_abc)

    def test_loaddata_immediate_access(self):
        source = """local c, b, a =
    mw.loadData('module:foo').c, mw.loadData('module:bar').b, mw.loadData('module:foo').a
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data_abc)

    def test_loader_require(self):
        source = "loader.require(\"foo\", 'bar')"
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code)

        source = "loader.lazy.require(\"foo\", 'bar')"
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code)

    def test_loader_require_binding(self):
        source = """local foo, bar =
    loader.require(\"foo\", 'bar')
foo.c() bar.b() foo.a()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code_abc)

        source = """local foo, bar =
        loader.lazy.require(\"foo\", 'bar')
foo.c() bar.b() foo.a()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code_abc)

    def test_loader_loaddata(self):
        source = "loader.loadData(\"foo\", 'bar')"
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data)

        source = "loader.lazy.loadData(\"foo\", 'bar')"
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data)

    def test_loader_loaddata_binding(self):
        source = """local foo, bar =
    loader.loadData(\"foo\", 'bar')
foo.c() bar.b() foo.a()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data_abc)

        source = """local foo, bar =
            loader.lazy.loadData(\"foo\", 'bar')
foo.c() bar.b() foo.a()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_data_abc)

    def test_bracket_access(self):
        foobar_code_bracket = [
            Import(name="Module:Bar", import_type="code", members=["[]"]),
            Import(name="Module:Foo", import_type="code", members=["[]"]),
        ]

        source = """local foo, bar =
    require('module:foo'), require('module:bar')
foo[c]() bar[b]() foo[a]()
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code_bracket)

        source = """local c, b, a =
    require('module:foo')[c], require('module:bar')[b], require('module:foo')[a]
"""
        result = findImportUsages(source)
        self.assertListEqual(result, foobar_code_bracket)


if __name__ == '__main__':
    unittest.main()
