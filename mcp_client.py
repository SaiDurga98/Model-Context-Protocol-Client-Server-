import sys
import asyncio
from typing import Optional, Any
import json
from pydantic import AnyUrl
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client

# Now that we have our MCP server working, it's time to build the client side. 
# The client is what allows our application code to communicate with the MCP server and access its functionality.
# The MCP client consists of two main components:

# MCP Client - A custom class we create to make using the session easier
# Client Session - The actual connection to the server (part of the MCP Python SDK)
# The client session requires careful resource management - we need to properly clean up connections when we're done.
# That's why we wrap it in our own class that handles all the cleanup automatically.

# Our CLI code uses the client to:

# Get a list of available tools to send to Claude
# Execute tools when Claude requests them

class MCPClient:
    def __init__(
        self,
        command: str,
        args: list[str],
        env: Optional[dict] = None,
    ):
        self._command = command
        self._args = args
        self._env = env
        self._session: Optional[ClientSession] = None
        self._exit_stack: AsyncExitStack = AsyncExitStack()

    async def connect(self):
        server_params = StdioServerParameters(
            command=self._command,
            args=self._args,
            env=self._env,
        )
        stdio_transport = await self._exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        _stdio, _write = stdio_transport
        self._session = await self._exit_stack.enter_async_context(
            ClientSession(_stdio, _write)
        )
        await self._session.initialize()

    def session(self) -> ClientSession:
        if self._session is None:
            raise ConnectionError(
                "Client session not initialized or cache not populated. Call connect_to_server first."
            )
        return self._session
    
# We need to implement two essential functions: list_tools() and call_tool().

# List Tools Function
# This function gets all available tools from the MCP server:
# It's straightforward - we access our session (the connection to the server), 
# call the built-in list_tools() method, and return the tools from the result.

    async def list_tools(self) -> list[types.Tool]:
        #  Return a list of tools defined by the MCP server
        result = await self.session().list_tools()
        return result.tools
# Call Tool Function
# This function executes a specific tool on the server:
# We pass the tool name and input parameters (provided by Claude) to the server and return the result.

# Try asking: "What is the contents of the report.pdf document?"

# Here's what happens behind the scenes:

# Your application uses the client to get available tools
# These tools are sent to Claude along with your question
# Claude decides to use the read_doc_contents tool
# Your application uses the client to execute that tool
# The result is returned to Claude, who then responds to you

    async def call_tool(
        self, tool_name: str, tool_input: dict
    ) -> types.CallToolResult | None:
        #  Call a particular tool and return the result
        return await self.session().call_tool(tool_name, tool_input)

# It calls the session's list prompts function and returns the prompts

    async def list_prompts(self) -> list[types.Prompt]:
        #  Return a list of prompts defined by the MCP server
        result = await self.session().list_prompts()
        return result.prompts
# The get_prompt method is more interesting because it handles variable interpolation. 
# When you request a prompt, you provide arguments that get passed to the prompt function as keyword arguments
# For example, if your server has a format_document prompt that expects a doc_id parameter, 
# the arguments dictionary would contain {"doc_id": "plan.md"}. This value gets interpolated into the prompt template.
# Testing Prompts in Action
# Once implemented, you can test prompts through the CLI. When you type a slash (/), available prompts appear as commands.
# Selecting a prompt like "format" will prompt you to choose from available documents.
# After selecting a document, the system sends the complete prompt to Claude. 
# The AI receives both the formatting instructions and the document ID, then uses available tools to fetch and process the content.
    async def get_prompt(self, prompt_name, args: dict[str, str]):
        # Get a particular prompt defined by the MCP server
        result = await self.session().get_prompt(prompt_name, args)
        return result.messages
    
# Resources in MCP allow your server to expose information that can be directly included in prompts, rather than requiring tool calls to access data.
# This creates a more efficient way to provide context to AI models.

# when a user types something like "What's in the @..." our code recognizes this as a resource request, 
# sends a ReadResourceRequest to the MCP server, and gets back a ReadResourceResult with the actual content.

# To enable resource access in your MCP client, you need to implement a read_resource function.
# The core function makes a request to the MCP server and processes the response based on its MIME type

# When you request a resource, the server returns a result with a contents list. We access the first element since we typically only need one resource at a time. The response includes:

# The actual content (text or data)
# A MIME type that tells us how to parse the content
# Other metadata about the resource

# Once implemented, you can test the resource functionality through your CLI application. When you type "@" followed by a resource name, the system will:

# Show available resources in an autocomplete list
# Let you select a resource using arrow keys and space
# Include the resource content directly in your prompt
# Send everything to the AI model without requiring additional tool calls
# This creates a much smoother user experience compared to having the AI model make separate tool calls to access document contents. 
# The resource content becomes part of the initial context, allowing for immediate responses about the data.
    async def read_resource(self, uri: str) -> Any:
        #  Read a resource, parse the contents and return it
        result = await self.session().read_resource(AnyUrl(uri))
        resource = result.contents[0]
    
        if isinstance(resource, types.TextResourceContents):
            if resource.mimeType == "application/json":
                return json.loads(resource.text)
        return resource.text

    async def cleanup(self):
        await self._exit_stack.aclose()
        self._session = None

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()


# For testing
async def main():
    async with MCPClient(
        # If using Python without UV, update command to 'python' and remove "run" from args.
        command="uv",
        args=["run", "mcp_server.py"],
    ) as _client:
        pass


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(main())
