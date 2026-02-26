import { encode } from '@toon-format/toon';
import * as fs from 'fs';

function main() {
    const args = process.argv.slice(2);
    let input = '';
    let outputFile = '';

    // Extract basic flags
    const ioArgs = args.filter(arg => {
        if (arg.startsWith('-o=') || arg.startsWith('--output=')) {
            outputFile = arg.split('=')[1];
            return false;
        }
        return true;
    });

    if (ioArgs.length > 0) {
        // Read from file
        const filePath = ioArgs[0];
        try {
            input = fs.readFileSync(filePath, 'utf-8');
        } catch (e: any) {
            console.error(`Error reading file ${filePath}: ${e.message}`);
            process.exit(1);
        }
    } else {
        // Try reading from stdin
        try {
            input = fs.readFileSync(0, 'utf-8');
        } catch (e: any) {
            console.error("No input provided. Please provide a JSON file or pipe JSON to stdin.");
            process.exit(1);
        }
    }

    if (!input.trim()) {
        console.error("Empty input. Provide valid JSON.");
        process.exit(1);
    }

    try {
        const parsed = JSON.parse(input);
        const toon = encode(parsed);
        
        if (outputFile) {
            fs.writeFileSync(outputFile, toon, 'utf-8');
            console.log(`Successfully wrote to ${outputFile}`);
        } else {
            console.log(toon);
        }
    } catch (e: any) {
        console.error(`Failed to parse JSON: ${e.message}`);
        process.exit(1);
    }
}

main();
