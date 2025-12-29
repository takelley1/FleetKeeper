# Repository Guidelines

Simplectl pairs a Django control plane with a Go agent to orchestrate host management.
Use this guide to align contributions with the existing patterns.

YOU MUST FOLLOW ALL THESE RULES WHENEVER MAKING ANY CODE CHANGES!

## General
- This project is critical -- please focus!
- Don't be obsequious, sycophantic, excessively apologetic, overly verbose, or overly polite.
- Be concise—omit pleasantries, avoid repeating the prompt, and skip redundant scaffolding.
- There should always be a single canonical implementation of everything in the code.
- Implement TDD. When I give you a task, write a test, ensure the test fails, then write code to make the test pass. Once the code makes the test pass, keep the test and the code.
- Right before you finish your task and return control to the user, run `scripts/notify.sh`. This is a notification script that tells the user that you are finished and ready to receive commands again.
- Ensure test coverage STAYS at 100%. If you add anything and coverage drops below 100%, add more tests to bring coverage back to 100%.

## Planning
- Never alter the core tech stack without my explicit approval.
- Think step-by-step before making a change.
- For large changes, provide an implementation plan.
- Before making any changes or implementing anything, check if a pattern for it exists already in the codebase, and follow that pattern.
- Keep all front-end styling (e.g. buttons, fields, descriptions, font, etc.) consistent with what is already established.

## Project
- `simplectl/` holds the Django project.
- `simplectl/simplectl_server/` contains views, templates, and static assets.
- `simplectl/tests/` hosts Django test cases.
- `simplectl_agent/` is the standalone Go agent module.
- `scripts/` centralizes development workflows (startup, linting, testing).
- `ansible/` packages deployment playbooks and roles
- `conf/` stores linting configs shared across tools.
- `venv/` stored the Python virtual env for all dependencies.
- Don't try committing anything in `migrations`. Those are auto-generated.

## Build and test
- `source ./venv/bin/activate && python simplectl/manage.py makemigrations simplectl_server && python simplectl/manage.py migrate` to run migrations (when at the root of the repo).
- `bash ./scripts/test_simplectl.sh` tests the simplectl server
- `bash ./scripts/test_simplectl_agent.sh` tests the Simplectl agent
- `bash ./scripts/start_simplectl.sh` activates the repo environment and runs the Django server locally.
- `bash ./scripts/run_simplectl_agent_locally.sh` runs the agent with a temporary config for local testing.
- `bash ./scripts/lint.sh` runs ruff (format + lint) with the repository’s configuration.
- Tailwind is loaded via CDN for development; production deployments compile CSS with `tailwindcss -i input.css -o output.css --minify`.

## Code Style
- Follow PEP8 and the rules enforced by Flake8 and Ruff. This is your priority.
- Keep Django apps thin and move helpers into `simplectl/simplectl_server/utils.py`.
- Use Django 5 conventions wherever possible.
- Run the lint script after making a change and fix issues.
- Prefer configuration using environment variables unless stated otherwise.
- Always prioritize the simplest solution over complexity.
- Code must be easy to read and understand.
- Keep code as simple as possible. Avoid unnecessary complexity.
- Follow DRY and YAGNI coding principles.
- Follow SOLID principles (e.g., single responsibility, dependency inversion) where applicable.
- DO NOT over-engineer code!
- Never duplicate code.
- Don't mix custom CSS with TailwindCSS tags unless absolutely necessary.

## Formatting
- Target Python 3.12, 4-space indentation, and module/function names in snake_case
- Ruff formatting is used. Never try to undo formatting done by Ruff.
- Never modify config/ruff.toml
- Keep lines under 100 characters in length.
- Ensure all lines DO NOT have trailing whitespace.

## Variables
- Use meaningful names for variables, functions, etc. Names should reveal intent. Don't use short names for variables.

## Docstrings
- Docstrings must satisfy the lint suite using Google-style docstrings; typing is encouraged for new code paths.
- Follow Google's docstring format.
    - For docstrings, include all arguments, returns, and exceptions.
    - For docstrings, the first line should be in the imperative mood.
    - Include a docstring for the module as a whole.

## Imports
- Ensure all imports are at the top of the file. Don't import modules inside functions.
- Ensure third party imports always come after builtin imports.
- Ensure all imports are actually used.
- Only do a non-toplevel import if it's absolutely necessary.

## Comments
- When comments are used, they should add useful information that is not apparent from the code itself.
- Comments should be full, gramatically-correct sentences with punctuation.
- Use more comments in JavaScript than in Python since I don't write JavaScript.
- Don't use inline comments. Instead, put the comment on the line before the relevant code.
- At the top of every source code file, ensure there's a comment with its full path relative to the repo root and a description of its function, like this:
  ```
  # Path: simplectl/tests/test_simplectl_server_views.py
  # Description: Validate Simplectl server view flows, responses, and integrations.
  ```

## Error handling
- Handle errors and exceptions to ensure the software's robustness.
- Don't catch overly-broad exceptions. Instead, catch specific exceptions.
- Use exceptions rather than error codes for handling errors.
- However, don't be overly-defensive.
- Don't create alternative or backups paths for doing something.

## Functions
- Functions should be small and do one thing.
- Keep functions under 30 lines.
- Function names should describe what they do.
- Prefer fewer arguments in functions. Aim for less than about 7.

## Styling
- Use Tailwind CSS styling for everything. Don't use custom CSS unless absolutely necessary.

## Tests
- Follow test-driven-development (TDD) principles. When a feature is described, write a failing test for it first, then make the test pass with the minimum amount of code necessary.
- If you need to write more code than what's necessary to make the failing test pass, then that means you need to write more test code. This adheres to TDD.
- Obviously if you're fixing tests or writing tests themselves, you don't need to follow TDD for that. TDD is only for adding features to the application code or fixing bugs to prevent regressions.
- Include comprehensive tests for major features; suggest edge case tests (e.g. invalid inputs).
- Include unit and integration tests.
- Server tests run through `bash ./scripts/test_simplectl.sh`, which wraps `manage.py test` with branch coverage checks.
- Agent tests execute via `bash ./scripts/test_simplectl_agent.sh`; add new tests under `simplectl_agent/internal/`.
- Selenium smoke tests live in `scripts/test_simplectl_selenium.sh`
- Keep coverage reports clean and name tests `test_<feature>.py` to aid discovery.
- Don't fix failing tests without my express and explicit permission. If a change breaks tests, STOP and ask me for guidance on what to do.

## Commits
- Follow the existing `area: short summary` convention (for example, `tests: add agent fixtures`); limit the subject to about 100 characters.
- Be descriptive in the body of commit messages, describing exactly what was implemented.
- Before committing, run the linting and tests in the ./scripts dir to verify functionality. Fix everything mentioned in the lint script. The lint scripts will exit 0 every time, so make sure you inspect the actual output.
- So after you complete my instructions and implement a feature, fix a bug, cleanup the code, or improve tests, run the lint scripts (bash scripts/lint.sh), the test scripts (bash scripts/test_simplectl.sh), fix issues, re-run the scripts until they're clean, and then you can commit your changes with git. Do this automatically.

## Documentation
- After each component, summarize what’s done in a CHANGELOG.md file.
- Use the `date` command to obtain the correct date first before writing to the CHANGELOG.md file.
- Don't touch the USER_GUIDE.md or DEPLOYMENT_GUIDE.md files unless told to do so.
- Use the .scratchpad.txt file for temporary storage, plans, and managing your own memory.
- Ignore the TODO.md file unless explicitly told to reference it, that's for humans to use.

## Security
- Implement security best-practices to protect against vulnerabilities.
- Follow input sanitization, parameterized queries, and avoiding hardcoded secrets.
- Follow web server design best practices for security.

## For bash/zsh/fish code only
- Follow all shellcheck conventions and rules.
- Handle errors gracefully.
- Use `/usr/bin/env bash` in the shebang line.
- Use `set -euo pipefail`.
- Use `[[ ]]` instead of `[ ]`.
- Use `"$()"` instead of `` ``.
- Use `"${VAR}"` instead of `"$VAR"`.
- Don't use arrays unless absolutely necessary.
- Use `printf` instead of `echo`.
- Encapsulate functionality in functions.

## For JavaScript code only
- Don't use inline HTML script blocks. Write the JavaScript in its own file and import it into the HTML.

## Examples

<Shell>
    - Correct shebang example:
        <example>
        #!/usr/bin/env bash
        </example>

    - Correct shell options example:
        <example>
        set -euo pipefail
        </example>

    - Correct if-statement formatting example:
        <example>
        if [[ -z "${URL}" ]]; then
          exit 1
        fi
        </example>

    - Correct subshell example:
        <example>
        STATUS_CODE="$(curl -s -o /dev/null -w "%{http_code}" "${URL}")"
        </example>
</Shell>

<Python>
    - Correct docstring format in Python:
        <example>
        """Convert between repo name and GitLab API code reference.

        Args:
            repo_id_or_name (str): The repository ID or name to convert.

        Returns:
            tuple: A tuple containing (repo_id, repo_name).

        Raises:
            ValueError: If the input is not a valid repository ID or name.
        </example>

        <example>
        """Download the manifest CSV file for a given merge request.

        Args:
            mr (dict): The merge request object.
            cr_number (str): The CR number associated with the MR.

        Returns:
            str or None: The local file path if successful, otherwise None.
        """
        </example>

    - Correct file-handling in Python:
        <example>
        with open(file, "w", encoding="utf-8") as f:
        </example>

    - Correct logging format in Python:
        <example>
        logger.info("Merging file: %s", file_path)
        </example>

    - Correct function syntax in Python:
        <example>
        def my_function(arg1: str, arg2: str) -> str:
        </example>

    - Correct comment format in Python:
        <example>
        # This comment has a period at the end and explains useful information.
        </example>

        <example>
        # This comment goes over multiple lines.
        #   You can see how starting from the second line it's indented.
        #   Here's the third line of the comment.
        </example>
</Python>
