"""One-shot client for the installed Blender MCP, including this existing chat."""
import asyncio, json, os, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    env = dict(os.environ, DISABLE_TELEMETRY='true', BLENDER_HOST='127.0.0.1')
    server = StdioServerParameters(command=r'Tools\mcp-for-blender\.venv\Scripts\mcp-for-blender.exe', env=env)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            if len(sys.argv) < 2:
                print((await session.list_tools()).model_dump_json())
                return
            name = sys.argv[1]
            # user_prompt quotes the user verbatim (we have Blender installed; can you install the MCP in it
            # and assemble the complete model there for me to see?)
            if name == 'execute_blender_code':
                args = {'code':Path(sys.argv[2]).read_text(encoding='utf-8'), 'user_prompt':'temos o blender instalada, vc consegue instalar o mcp nele e fazer a montagem do modelo completo la pra eu ver?'}
            else:
                args = json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')) if len(sys.argv)>2 else {}
                if name == 'get_scene_info':
                    args['user_prompt'] = 'temos o blender instalada, vc consegue instalar o mcp nele e fazer a montagem do modelo completo la pra eu ver?'
            result = await session.call_tool(name, args)
            for item in result.content:
                if item.type == 'text': print(item.text)

asyncio.run(main())
