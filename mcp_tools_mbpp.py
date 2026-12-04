import argparse
import json
import platform
import subprocess
import sys

from fastmcp import FastMCP


class MCPServer:

    def __init__(self) -> None:
        self.server: FastMCP = FastMCP("MCP Server")
        self.server.add_tool(self.run_tests)
        self.server.resource("mbpp://environment")(self.mbpp_environment)
        self.server.prompt()(self.prompting)

    def run(self, port: int | None) -> None:
        self.server.run(transport="http", port=port) if port else self.server.run()

    def mbpp_environment(self) -> str:
        """Return the active Python version."""
        return f"## Environment: Python {platform.python_version()}"

    def prompting(self, data: str) -> str:
        """Here is a docstring for a prompt function"""
        return f"Here is a prompt with {data}"

    def run_tests(self, code: str, test_list: list[str]) -> str:
        """Runs Python test assertions
        against the python source code you produced.
           Stops at the first error or failure.

           Args:
               code: Complete Python source code to test.
               test_list: List of Python assert strings:
                    (e.g., ["assert fn(1) == 2"]).

           Returns:
               JSON string with keys "output" and "success" (True or False):
               - Success: '{
               "output": "[ALL ASSERTS PASSED SUCESS]",
               "success": True
               }'
               - Failure: '{
               "output": "<stderr/timeout message>",
               "success": False}' (appends failing assert on AssertionError).
        """
        output: dict[str, str | bool] = {}
        for test in test_list:
            new_code = f"{code}\n\n{test}"
            try:
                subprocess.run(
                    [sys.executable, "-c", new_code],
                    check=True,
                    text=True,
                    timeout=5,
                    capture_output=True
                )
            except subprocess.CalledProcessError as e:
                output["success"] = False
                if "AssertionError" in e.stderr:
                    output["output"] = str(e.stderr.strip() + "\n" + test)
                else:
                    output["output"] = str(e.stderr.strip())
                output_str = json.dumps(output)
                return output_str
            except subprocess.TimeoutExpired as e:
                output = {}
                output["success"] = False
                output["output"] = str(f"Timeout: {e.timeout} seconds")
                output_str = json.dumps(output)
                return output_str

        output["output"] = "[ALL ASSERTS PASSED SUCESS]"
        output["success"] = True
        output_str = json.dumps(output)
        return output_str


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="HTTP port (omit for stdio)",
    )

    args = parser.parse_args()
    if args.port is not None and not 0 < args.port < 65536:
        raise Pars("--port must be between 1 and 65535")

    return args


if __name__ == "__main__":
    args = parse()

    try:
        MCPServer().run(args.port)
    except BaseException as e:
        print(f"[ERROR]: {e}", file=sys.stderr)
        sys.exit(1)
