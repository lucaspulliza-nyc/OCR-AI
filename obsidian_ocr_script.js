// --------------------------------------------------------------------------------------
// Obsidian OCR Script
// --------------------------------------------------------------------------------------
// This script:
// 1. Identifies the 150 largest PDF files in your vault.
// 2. Creates a list of their absolute paths.
// 3. Runs the Chandra OCR batch processor using the provided Python script.
//
// USAGE:
// 1. Ensure you have the 'chandra' repo cloned and dependencies installed.
// 2. Configure the paths below (PYTHON_PATH, REPO_PATH).
// 3. Run this script in Obsidian (e.g., using Templater or QuickAdd).
// --------------------------------------------------------------------------------------

const fs = require('fs');
const path = require('path');
const { exec } = require('child_process');

// --- CONFIGURATION --------------------------------------------------------------------
// Path to your python executable (must have chandra dependencies installed)
// Example: '/Users/jules/chandra/.venv/bin/python'
const PYTHON_PATH = 'python';

// Path to the root of the OCR-AI (chandra) repository
// Example: '/Users/jules/code/chandra'
const REPO_PATH = '/path/to/chandra/repo';

// Output folder relative to Vault root
const OUTPUT_FOLDER_NAME = 'OCR_Output';
// --------------------------------------------------------------------------------------

async function main() {
    console.log("Starting OCR Batch Process...");

    // 1. Get all PDF files and sort by size
    const allFiles = app.vault.getFiles();
    const pdfFiles = allFiles.filter(f => f.extension.toLowerCase() === 'pdf');

    // Sort by size descending
    pdfFiles.sort((a, b) => b.stat.size - a.stat.size);

    // Take top 150
    const topFiles = pdfFiles.slice(0, 150);
    console.log(`Found ${topFiles.length} PDF files to process.`);

    if (topFiles.length === 0) {
        new Notice("No PDF files found.");
        return;
    }

    // 2. Get absolute paths
    // Obsidian's FileSystemAdapter gives us the base path of the vault
    let adapter = app.vault.adapter;
    if (!adapter || !adapter.getBasePath) {
        new Notice("Cannot determine vault base path.");
        return;
    }
    const vaultBasePath = adapter.getBasePath();

    const filePaths = topFiles.map(f => {
        // Construct absolute path
        return path.join(vaultBasePath, f.path);
    });

    // 3. Create a JSON file listing the paths
    const jsonListPath = path.join(vaultBasePath, 'ocr_batch_list.json');
    fs.writeFileSync(jsonListPath, JSON.stringify(filePaths, null, 2));
    console.log(`Wrote file list to ${jsonListPath}`);

    // 4. Determine output directory (absolute path)
    const outputDir = path.join(vaultBasePath, OUTPUT_FOLDER_NAME);
    if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
    }

    // 5. Construct Python Command
    const scriptPath = path.join(REPO_PATH, 'chandra', 'scripts', 'batch_process.py');

    // Command: <PYTHON_PATH> <SCRIPT_PATH> --file-list <JSON_PATH> --output-dir <OUTPUT_DIR> --method hf

    // Escape paths for shell
    const quote = (str) => `"${str}"`;

    const command = `${quote(PYTHON_PATH)} ${quote(scriptPath)} --file-list ${quote(jsonListPath)} --output-dir ${quote(outputDir)} --method hf`;

    console.log("Executing command:", command);
    new Notice("Starting OCR processing. Check console for details.");

    // Prepare Environment Variables
    const env = { ...process.env, PYTHONPATH: REPO_PATH };

    const child = exec(command, { maxBuffer: 1024 * 1024 * 10, env: env }, (error, stdout, stderr) => {
        if (error) {
            console.error(`Exec error: ${error}`);
            new Notice(`OCR Error: ${error.message}`);
            return;
        }
        console.log(`stdout: ${stdout}`);
        if (stderr) console.error(`stderr: ${stderr}`);

        new Notice("OCR Batch Processing Complete!");
    });

    // Optional: Stream output to console
    child.stdout.on('data', (data) => console.log(data.toString()));
    child.stderr.on('data', (data) => console.error(data.toString()));
}

module.exports = main; // If using as a module/QuickAdd

// If running directly (e.g. Templater user script context usually has 'app' defined)
// but checking module.parent is tricky in some contexts.
// A safe bet for Templater:
if (typeof app !== 'undefined' && typeof module !== 'undefined' && !module.parent) {
     main().catch(err => console.error(err));
}
