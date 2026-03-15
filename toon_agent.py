import os
import sys
import json
import asyncio
import logging
import argparse
import subprocess
import re
from dotenv import load_dotenv
from azure.identity.aio import DefaultAzureCredential
from semantic_kernel.agents import AzureAIAgent
from src.AzureAIAgentWrapper import AzureAIAgentWrapper

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def load_config():
    with open('config.json', 'r') as json_file:
        return json.load(json_file)

def get_system_prompt(system_prompt_file_location: str) -> str:
    with open(system_prompt_file_location, 'r') as f:
        return f.read()

def clean_json_response(response_text: str) -> str:
    response_text = response_text.strip()
    match = re.search(r'```(?:json)?\s*(.*?)\s*```', response_text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return response_text

def run_toony_conversion(json_input: str, output_file: str = None):
    cmd = ["npx", "tsx", "toony/main.ts"]
    if output_file:
        cmd.append(f"--output={output_file}")
    
    logging.info(f"Running toony script: {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        input=json_input,
        text=True,
        capture_output=True
    )
    
    if result.returncode != 0:
        logging.error(f"Error running toony conversion: {result.stderr}")
        return False
    
    if output_file:
        logging.info(f"Successfully created: {output_file}")
    else:
        print(result.stdout)
    return True

async def main():
    parser = argparse.ArgumentParser(description="Convert Plaintext or JSON to TOON format")
    parser.add_argument("--input", required=True, help="Path to input file (.txt or .json)")
    parser.add_argument("--output", help="Optional path to output .toon file")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        logging.error(f"Input file not found: {args.input}")
        sys.exit(1)
        
    ext = os.path.splitext(args.input)[1].lower()
    
    with open(args.input, 'r') as f:
        file_content = f.read()

    if ext == '.json':
        logging.info("JSON input detected. Passing directly to TOON converter.")
        # Pass directly to toony
        run_toony_conversion(file_content, args.output)
        return
        
    # Otherwise, we assume it's plaintext, need to use the agent
    logging.info("Plaintext input detected. Initializing Azure AI Agent for JSON conversion...")
    load_dotenv()
    config = load_config()
    
    # Override system prompt for this specific task
    config['system_prompt_path'] = 'src/prompts/english_to_toon_prompt.txt'
    config['agent_name'] = 'toon-converter'
    config['system_prompt'] = get_system_prompt(config['system_prompt_path'])
    config['upload_file_paths'] = [] # Disable file search tool
    
    async with (
        DefaultAzureCredential() as credential,
        AzureAIAgent.create_client(credential=credential) as client,
    ):
        try:
            dev_agent_wrapper = AzureAIAgentWrapper(client, config)
            dev_agent = await dev_agent_wrapper.create_agent()
            
            prompt = f"Convert the following plain English text into a structured JSON representation.\n\nTEXT:\n{file_content}"
            logging.info("Sending request to Azure AI Agent...")
            
            full_response = ""
            async for response in dev_agent.invoke(messages=prompt):
                if hasattr(response, 'content'):
                    full_response += str(response.content)
                else:
                    full_response += str(response)

            logging.info("Received response from agent.")
            cleaned_json = clean_json_response(full_response)
            
            # Validate JSON
            try:
                json.loads(cleaned_json)
                logging.info("Agent produced valid JSON.")
            except json.JSONDecodeError as e:
                logging.error(f"Agent did not produce valid JSON. Error: {e}\nRaw Response:\n{full_response}")
                sys.exit(1)
                
            logging.info("Passing generated JSON to TOON converter...")
            run_toony_conversion(cleaned_json, args.output)
            
        finally:
            await dev_agent_wrapper.delete_agent()

if __name__ == "__main__":
    asyncio.run(main())
