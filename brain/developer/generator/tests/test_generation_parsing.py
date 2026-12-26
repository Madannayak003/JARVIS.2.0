import unittest
from types import SimpleNamespace

from brain.developer.generator.generator import Generator
from brain.developer.generator.parsers.response_parser import ResponseParser


class FixedProvider:
    def __init__(self, response):
        self.response = response

    def generate(self, prompt):
        return self.response


class GenerationParsingTests(unittest.TestCase):
    def test_single_plain_file_with_standard_header(self):
        project = ResponseParser().parse(
            "# FILE: 2LedBlink.ino\nvoid setup() {}\n"
        )
        self.assertTrue(project.generated)
        self.assertEqual(project.file_count, 1)
        self.assertEqual(project.files[0].path, "2LedBlink.ino")

    def test_multiple_files_and_nested_paths(self):
        project = ResponseParser().parse(
            "# FILE: README.md\nreadme\n"
            "# FILE: src/main.py\nprint(1)\n"
        )
        self.assertTrue(project.generated)
        self.assertEqual(project.file_count, 2)
        self.assertEqual(
            [item.path for item in project.files],
            ["README.md", "src/main.py"],
        )

    def test_fenced_content_and_markdown_heading_variant(self):
        project = ResponseParser().parse(
            "## FILE: src/main.py\n"
            "```python\nprint(1)\n```\n"
        )
        self.assertTrue(project.generated)
        self.assertEqual(project.files[0].markdown_language, "python")
        self.assertEqual(project.files[0].content, "print(1)")

    def test_empty_response_remains_invalid(self):
        project = ResponseParser().parse("")
        self.assertFalse(project.generated)
        self.assertEqual(project.files, [])
        self.assertIn("Empty response", project.errors[0])

    def test_generator_populates_generated_project(self):
        generator = Generator()
        generator.provider = FixedProvider(
            "# FILE: main.py\n```python\nprint(1)\n```\n"
        )
        context = SimpleNamespace(
            prompt_result=SimpleNamespace(),
            analysis=SimpleNamespace(
                language="Python",
                framework="",
                workspace="Python",
                project_type="Python",
                runtime="Python",
                board="",
            ),
            user_request="Create a Python project",
            generated_project=None,
        )

        project = generator.generate(context)

        self.assertTrue(project.generated)
        self.assertEqual(project.file_count, 1)
        self.assertEqual(project.files[0].path, "main.py")
        self.assertIs(context.generated_project, project)


if __name__ == "__main__":
    unittest.main()
