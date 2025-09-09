from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.prompts import base
from pydantic import Field

# Building an MCP server becomes much simpler when you use the official Python SDK. 
# Instead of writing complex JSON schemas by hand, you can define tools with decorators and let the SDK handle the heavy lifting.
# In this example, we're creating a document management server with two core tools: one to read documents and another to update them. 
# All documents exist in memory as a simple dictionary where keys are document IDs and values are the content.


# The Python MCP SDK makes server creation straightforward. You can initialize a server with just below line:
mcp = FastMCP("DocumentMCP", log_level="ERROR")


docs = {
    "deposition.md": "This deposition covers the testimony of Angela Smith, P.E.",
    "report.pdf": "The report details the state of a 20m condenser tower.",
    "financials.docx": "These financials outline the project's budget and expenditures.",
    "outlook.pdf": "This document presents the projected future performance of the system.",
    "plan.md": "The plan outlines the steps for the project's implementation.",
    "spec.txt": "These specifications define the technical requirements for the equipment.",
}

# The SDK uses decorators to define tools. Instead of writing JSON schemas manually, you can use Python type hints and field descriptions. 
# The SDK automatically generates the proper schema that Claude can understand.

# Tool to read a document and Python MCP SDK takes care of creating the json schema

# The decorator specifies the tool name and description, while the function parameters define the required arguments. 
# The Field class from Pydantic provides argument descriptions that help Claude understand what each parameter expects.
@mcp.tool(
    name="read_doc_contents",
    description="Read the contents of a document and return it as a string."
)
def read_document(
    doc_id: str = Field(description="Id of the document to read")
):
    if doc_id not in docs:
        raise ValueError(f"Doc with id {doc_id} not found")
    return docs[doc_id]
    
# Tool to write to a document
@mcp.tool(
    name="edit_document",
    description="Edit a document by replacing a string in the documents content with a new string"
)
def edit_document(
    doc_id: str = Field(description="Id of the document that to be edited"),
    old_str: str = Field(description="The text to replace. Must match exactly with whitespaces"),
    new_str: str = Field(description="The new text to insert in place of old text")

):
    if doc_id not in docs:
        raise ValueError(f"Doc with id {doc_id} not found")
    
    docs[doc_id] =  docs[doc_id].replace(old_str,new_str)
    

# Write a resource to return all doc id's
@mcp.resource(
    "docs://documents",
    mime_type="application/json" # tells client that server is returning json
)
def list_docs() -> list[str]:
    return list(docs.keys())


#  Write a resource to return the contents of a particular doc
@mcp.resource(
    "docs://documents/{doc_id}",
    mime_type="plain/text"
)
def fetch_doc(doc_id: str) -> str:
    if doc_id not in docs:
        raise ValueError(f"Doc with id {doc_id} not found")
    return docs[doc_id]
#  Write a prompt to rewrite a doc in markdown format.

# Prompts in MCP servers let you define pre-built, high-quality instructions that clients can use instead of writing their own prompts from scratch. 
# Think of them as carefully crafted templates that give better results than what users might come up with on their own.
# users can already ask Claude to do most tasks directly. For example, a user could type "reformat the report.pdf in markdown" and get decent results. 
# But they'll get much better results if you provide a thoroughly tested, specialized prompt that handles edge cases and follows best practices.

# As the MCP server author, you can spend time crafting, testing, and evaluating prompts that work consistently across different scenarios. Users benefit from this expertise without having to become prompt engineering experts themselves.

# Let's implement a practical example: a format command that converts documents to markdown. 
# Users will type /format doc_id and get back a professionally formatted markdown version of their document.

# The workflow looks like this:

# User types / to see available commands
# They select format and specify a document ID
# Claude uses your pre-built prompt to read and reformat the document
# The result is clean markdown with proper headers, lists, and formatting
@mcp.prompt(
    name="format",
    description="Rewrites the contents of the document in markdown format."
)
def format_doc(
    doc_id: str = Field(description="Id of document to format")
    ) -> list[base.Message]:

     prompt = f"""
Your goal is to reformat a document to be written with markdown syntax.

The id of the document you need to reformat is:
<document_id>
{doc_id}
</document_id>

Add in headers, bullet points, tables, etc as necessary. Feel free to add in structure.
Use the 'edit_document' tool to edit the document. After the document has been reformatted...
"""
    
     return [
        base.UserMessage(prompt)
    ]

# TODO: Write a prompt to summarize a doc


if __name__ == "__main__":
    mcp.run(transport="stdio")
