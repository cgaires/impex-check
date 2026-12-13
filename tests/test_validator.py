"""Tests for impex_check.validator (stdlib unittest, no dependencies)."""

import unittest

from impex_check.validator import has_errors, split_impex_fields, validate_text


def codes(issues):
    return sorted((issue.code, issue.severity) for issue in issues)


class TestSplitFields(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(split_impex_fields("a;b;c;"), ["a", "b", "c", ""])

    def test_semicolon_inside_quotes_does_not_split(self):
        self.assertEqual(
            split_impex_fields('"Jacket; Winter";x;'),
            ['"Jacket; Winter"', "x", ""],
        )


class TestValidator(unittest.TestCase):
    def test_clean_file(self):
        text = (
            "$lang=en\n"
            "INSERT_UPDATE Product;code[unique=true];name[lang=$lang];\n"
            ";p1;Shirt;\n"
            ";p2;Jeans;\n"
        )
        self.assertEqual(validate_text(text), [])

    def test_comments_and_empty_lines_ignored(self):
        text = (
            "# a comment\n"
            "\n"
            "#% impex.setLocale( 'en' )\n"
            "INSERT_UPDATE Product;code[unique=true];\n"
            ";p1;\n"
        )
        self.assertEqual(validate_text(text), [])

    def test_header_without_trailing_semicolon_is_ok(self):
        # Real Impex headers end without ';' (only data lines end with it).
        text = (
            "INSERT_UPDATE Product;code[unique=true];name\n"
            ";p1;Shirt;\n"
        )
        self.assertEqual(validate_text(text), [])

    def test_missing_semicolon(self):
        text = (
            "INSERT_UPDATE Product;code[unique=true];name;\n"
            ";p1;Shirt\n"
        )
        found = [i for i in validate_text(text) if i.code == "missing-semicolon"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].line, 2)
        self.assertTrue(has_errors(validate_text(text)))

    def test_column_count(self):
        text = (
            "INSERT_UPDATE Product;code[unique=true];name;price;\n"
            ";p1;Shirt;\n"
        )
        found = [i for i in validate_text(text) if i.code == "column-count"]
        self.assertEqual(len(found), 1)
        self.assertIn("Expected 3 columns", found[0].message)

    def test_duplicate_insert_update_key(self):
        text = (
            "INSERT_UPDATE Product;code[unique=true];name;\n"
            ";p1;Shirt;\n"
            ";p1;Shirt Again;\n"
        )
        found = [i for i in validate_text(text) if i.code == "duplicate-key"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].line, 3)

    def test_duplicate_key_only_for_insert_update(self):
        # Same key twice under INSERT is not flagged by this rule.
        text = (
            "INSERT Product;code;name;\n"
            ";p1;Shirt;\n"
            ";p1;Shirt Again;\n"
        )
        self.assertNotIn("duplicate-key", [i.code for i in validate_text(text)])

    def test_undefined_macro(self):
        text = (
            "INSERT_UPDATE Product;code[unique=true];name[lang=$missing];\n"
            ";p1;Shirt;\n"
        )
        found = [i for i in validate_text(text) if i.code == "undefined-macro"]
        self.assertEqual(len(found), 1)

    def test_unused_macro_is_warning_only(self):
        text = (
            "$unused=never-used\n"
            "INSERT_UPDATE Product;code[unique=true];\n"
            ";p1;\n"
        )
        issues = validate_text(text)
        found = [i for i in issues if i.code == "unused-macro"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")
        self.assertFalse(has_errors(issues))

    def test_data_before_header(self):
        text = ";p1;Shirt;\n"
        found = [i for i in validate_text(text) if i.code == "no-header"]
        self.assertEqual(len(found), 1)

    def test_bad_header(self):
        text = "INSERT_UPDATE;\n;p1;\n"
        found = [i for i in validate_text(text) if i.code == "bad-header"]
        self.assertTrue(found)

    def test_header_modes_reset_seen_keys(self):
        text = (
            "INSERT_UPDATE Product;code[unique=true];\n"
            ";p1;\n"
            "INSERT_UPDATE Category;code[unique=true];\n"
            ";p1;\n"
        )
        self.assertNotIn("duplicate-key", [i.code for i in validate_text(text)])


if __name__ == "__main__":
    unittest.main()
