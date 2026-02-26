import os
import json
import asyncio
import shutil
import logging
from dotenv import load_dotenv
from azure.identity.aio import DefaultAzureCredential

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
from semantic_kernel.agents import AzureAIAgent, AzureAIAgentThread
from src.AzureAIAgentWrapper import AzureAIAgentWrapper

def load_config():
    json_file = open('config.json')
    json_data = json.load(json_file)
    json_file.close() 
    return json_data

def get_system_prompt(system_prompt_file_location: str) -> str:
    system_prompt_file = open(system_prompt_file_location) #TODO put gpt generated prompts in the file
    system_prompt = system_prompt_file.read()
    system_prompt_file.close()
    return system_prompt

def preprocess_data(folder_path : str):
    file_map = {}
    upload_file_paths = []
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            file_path =os.path.join(root, file)
            relative_path = os.path.relpath(file_path, folder_path)
            extension = file_path.split('.')[-1]
            temp_path = file_path + '.txt'
            upload_file_paths.append(temp_path)
            shutil.copy2(file_path, temp_path) 
            file_map[relative_path] = {
                'filename' : file,
                'relative_path' : relative_path,
                'search_filename' : temp_path,
                'extension' : extension
            }
    return file_map, upload_file_paths

def cleanup_txt_files(file_paths: list):
    for path in file_paths:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception as e:
            logging.error(f"Error removing {path}: {e}")
    
async def main():
    logging.info("Starting up...")
    load_dotenv()
    config   = load_config()
    logging.info(f"Preprocessing input folder: {config['input_folder']}")
    file_map, upload_file_paths = preprocess_data(config['input_folder']) 
    system_prompt = get_system_prompt(config['system_prompt_path'])
    java_prompt_template = get_system_prompt('src/prompts/java_prompt.txt')
    misc_prompt_template = get_system_prompt('src/prompts/misc_prompt.txt')
    config['upload_file_paths'] = upload_file_paths
    config['system_prompt'] = system_prompt

    async with (
        DefaultAzureCredential() as credential,
        AzureAIAgent.create_client(credential=credential) as client,
    ):
        try:
            logging.info("Initializing Azure AI Agent...")
            dev_agent_wrapper = AzureAIAgentWrapper(client, config)
            dev_agent = await dev_agent_wrapper.create_agent()
            thread: AzureAIAgentThread = None
            try:
                for relative_path, metadata in file_map.items():
                    logging.info(f"Processing file: {relative_path}")
                    search_filename = metadata['search_filename']
                    extension = metadata['extension']
                    
                    if extension == 'java':
                        prompt = java_prompt_template.format(
                            extension=extension,
                            relative_path=relative_path,
                            search_filename=search_filename
                        )
                    else:
                        prompt = misc_prompt_template.format(
                            extension=extension,
                            relative_path=relative_path,
                            search_filename=search_filename
                        )
                    async for response in dev_agent.invoke(messages=prompt, thread=thread):
                        logging.info(f"Agent response for {relative_path}: {response}")
            finally:
                await thread.delete() if thread else None
                await dev_agent_wrapper.delete_agent()
                cleanup_txt_files(upload_file_paths)
                logging.info("Thread, agent, and file cleanup done!")
        finally:
            await client.close()
            logging.info("Azure AI Agent Client Closed!")

            
if __name__ == "__main__":
    asyncio.run(main())
