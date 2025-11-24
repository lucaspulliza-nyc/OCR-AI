import json
import logging
import sys
from pathlib import Path
from typing import List

from chandra.input import load_file
from chandra.model import InferenceManager
from chandra.model.schema import BatchInputItem

# Setup simple logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def save_merged_output(
    output_dir: Path,
    file_name: str,
    results: List,
    save_images: bool = True,
    save_html: bool = True,
    paginate_output: bool = False,
):
    """Save merged OCR results for all pages to output directory."""
    # Create subfolder for this file
    safe_name = Path(file_name).stem
    file_output_dir = output_dir / safe_name
    file_output_dir.mkdir(parents=True, exist_ok=True)

    # Merge all pages
    all_markdown = []
    all_html = []
    all_metadata = []
    total_tokens = 0
    total_chunks = 0
    total_images = 0

    # Process each page result
    for page_num, result in enumerate(results):
        # Add page separator for multi-page documents
        if page_num > 0 and paginate_output:
            all_markdown.append(f"\n\n{page_num}" + "-" * 48 + "\n\n")
            all_html.append(f"\n\n<!-- Page {page_num + 1} -->\n\n")

        all_markdown.append(result.markdown)
        all_html.append(result.html)

        # Accumulate metadata
        total_tokens += result.token_count
        total_chunks += len(result.chunks)
        total_images += len(result.images)

        page_metadata = {
            "page_num": page_num,
            "page_box": result.page_box,
            "token_count": result.token_count,
            "num_chunks": len(result.chunks),
            "num_images": len(result.images),
        }
        all_metadata.append(page_metadata)

        # Save extracted images if requested
        if save_images and result.images:
            images_dir = file_output_dir
            images_dir.mkdir(exist_ok=True)

            for img_name, pil_image in result.images.items():
                img_path = images_dir / img_name
                pil_image.save(img_path)

    # Save merged markdown
    markdown_path = file_output_dir / f"{safe_name}.md"
    with open(markdown_path, "w", encoding="utf-8") as f:
        f.write("".join(all_markdown))

    # Save merged HTML if requested
    if save_html:
        html_path = file_output_dir / f"{safe_name}.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write("".join(all_html))

    # Save combined metadata
    metadata = {
        "file_name": file_name,
        "num_pages": len(results),
        "total_token_count": total_tokens,
        "total_chunks": total_chunks,
        "total_images": total_images,
        "pages": all_metadata,
    }
    metadata_path = file_output_dir / f"{safe_name}_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"  Saved: {markdown_path} ({len(results)} page(s))")

def process_batch(file_list_path: Path, output_dir: Path, method: str = "hf", batch_size: int = 1):
    """
    Process a list of files specified in a JSON file.

    Args:
        file_list_path: Path to a JSON file containing a list of absolute file paths to process.
        output_dir: Directory where output should be saved.
        method: Inference method ('hf' or 'vllm').
        batch_size: Pages per batch.
    """
    print(f"Starting Batch Processing with method: {method}")

    try:
        with open(file_list_path, 'r', encoding='utf-8') as f:
            files_to_process = json.load(f)
    except Exception as e:
        print(f"Error reading file list from {file_list_path}: {e}")
        return

    if not isinstance(files_to_process, list):
        print(f"Error: JSON file {file_list_path} must contain a list of file paths.")
        return

    print(f"Found {len(files_to_process)} files to process.")

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading model ({method})...")
    try:
        model = InferenceManager(method=method)
        print("Model loaded successfully.")
    except Exception as e:
        print(f"Failed to load model: {e}")
        return

    for i, file_path_str in enumerate(files_to_process):
        file_path = Path(file_path_str)
        print(f"[{i+1}/{len(files_to_process)}] Processing: {file_path}")

        if not file_path.exists():
            print(f"  File not found: {file_path}")
            continue

        try:
            # Load images
            images = load_file(str(file_path), {})
            print(f"  Loaded {len(images)} pages.")

            all_results = []

            # Process pages
            for batch_start in range(0, len(images), batch_size):
                batch_end = min(batch_start + batch_size, len(images))
                batch_images = images[batch_start:batch_end]

                batch = [
                    BatchInputItem(image=img, prompt_type="ocr_layout")
                    for img in batch_images
                ]

                print(f"  Processing pages {batch_start + 1}-{batch_end}...")

                generate_kwargs = {
                    "include_images": True,
                    "include_headers_footers": False
                }

                results = model.generate(batch, **generate_kwargs)
                all_results.extend(results)

            save_merged_output(
                output_dir,
                file_path.name,
                all_results,
                save_images=True,
                save_html=True
            )

        except Exception as e:
            print(f"  Error processing {file_path}: {e}")
            import traceback
            traceback.print_exc()
            continue

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Batch process PDF files using Chandra OCR")
    parser.add_argument("--file-list", required=True, type=Path, help="JSON file containing list of file paths")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output directory")
    parser.add_argument("--method", default="hf", choices=["hf", "vllm"], help="Inference method")
    parser.add_argument("--batch-size", type=int, default=1, help="Batch size")

    args = parser.parse_args()

    process_batch(args.file_list, args.output_dir, args.method, args.batch_size)
