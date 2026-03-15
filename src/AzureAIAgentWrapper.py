from semantic_kernel.agents import AzureAIAgent
from azure.ai.projects.aio import AIProjectClient
from azure.ai.projects.models import FilePurpose, FileSearchTool
from semantic_kernel import Kernel
from src.plugins.file_writer import FileWriter
from datetime import timedelta

class AzureAIAgentWrapper():    
    def __init__(self, client : AIProjectClient, config : dict):
        self.client = client
        self.config = config
        self.uploaded_files = []
        self.vector_store = None
        self.file_search_tool = None
        self.agent = None
        self.kernel = None

    async def create_kernet(self):
        self.kernel = Kernel()
        self.kernel.add_plugin(FileWriter())
    

    async def create_agent(self) -> AzureAIAgent:
        if self.config.get('upload_file_paths'):
            await self.upload_files()
            await self.create_file_search_tool()
        
        await self.create_kernet()

        agent_kwargs = {
            "model": self.config['deployment_name'],
            "name": self.config['agent_name'],
            "instructions": self.config['system_prompt'],
            "temperature": self.config.get('agent_temperature', 0.2),
        }

        if self.file_search_tool:
            agent_kwargs["tools"] = self.file_search_tool.definitions
            agent_kwargs["tool_resources"] = self.file_search_tool.resources

        agent_definition = await self.client.agents.create_agent(**agent_kwargs)
        self.agent = AzureAIAgent(client=self.client, definition=agent_definition, kernel=self.kernel)
        self.agent.polling_options.run_polling_timeout = timedelta(minutes=30)
        return self.agent
    
    async def upload_files(self):
        if not self.config.get('upload_file_paths'):
            return
        
        for file_path in self.config['upload_file_paths']:
            _file = await self.client.agents.upload_file_and_poll(
                file_path=file_path,
                purpose=FilePurpose.AGENTS
            )
            self.uploaded_files.append(_file.id)

    async def create_file_search_tool(self):
        if not self.uploaded_files:
            raise RuntimeError("No files uploaded, cannot create vector store!")
        self.vector_store = await self.client.agents.create_vector_store_and_poll(
            file_ids=self.uploaded_files
        )
        self.file_search_tool = FileSearchTool(vector_store_ids=[self.vector_store.id])

    async def delete_agent(self):
        if not self.agent:
            raise RuntimeError("Agent doesn't exist!")
        await self.client.agents.delete_agent(self.agent.id)

