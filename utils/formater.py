import os, re, urllib, json
from langchain.schema import Document

# === Config path ===
IMAGE_DIR = os.getenv("IMAGE_DIR", "./public/pdf_image")


def inject_images_into_answer(answer_text):
    def replace_with_img(match):
        image_source = match.group(1).strip().rstrip("]")

        return (
            f'<div style="margin: 10px 0;">'
            f'<img src="{image_source}" '
            f'style="max-width: 100%; border-radius: 6px; border: 1px solid #ccc;" />'
            # f'<p style="font-size: 0.85em; color: #555;"><i>Hình ảnh: {}</i></p>'
            f'</div>'
        )

    return re.sub(r"\[source_img:\s*([^\]]+)\]", replace_with_img, answer_text)


# ==========================================================================================================

def reference_formater(context_docs: list) -> str:
    # input: list [str]
    # - References text
    # return: str
    # - Link injected references (must use ./public/..... folder)

    if not context_docs:
        return ""

    if isinstance(context_docs, str):
        context_docs = json.loads(context_docs)

    refs = "<details><summary>📚 Trích dẫn tài liệu:</summary>\n\n"

    for doc in context_docs:
        meta = {}
        if isinstance(doc, dict):
            meta = doc.get("metadata", {}) or {}
        elif isinstance(doc, Document):
            meta = doc.metadata or {}
        else:
            print(type(doc))

        page = meta.get("page", "n/a")
        source = meta.get("source", "n/a").replace("\\", "/").lstrip('.')
        name = source.split("/")[-1]
        url = f"{urllib.parse.quote(source)}#page={page}"

        refs += (f"Page **{page}** - {name}] [link]({url})\n")

        # page_range = meta.get("page_range", "n/a")
        # name = meta.get("name", "n/a")
        # refs += (f"Page **{page_range}** - {name}\n")

    refs += "</details>"
    return refs


# ===========================================================================================================

def remove_image_sections(text):
    pattern = re.compile(
        r'<div style="margin: 10px 0;">\s*'
        r'<img src="[^"]*"\s*'
        r'style="[^"]*"\s*/>\s*'
        r'<p style="[^"]*"><i>Hình ảnh: [^<]+</i></p>\s*'
        r'</div>',
        re.MULTILINE
    )
    return pattern.sub('', text)


import re


def clean_text_for_tts(text: str) -> str:
    # 1. Remove Code Blocks (```python ... ```)
    # We remove the entire block because code is usually hard to listen to.
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`[^`]*`', '', text)  # Inline code like `variable`

    # 2. Remove Markdown Links [Text](URL) -> "Text"
    # Keeps the text description, deletes the URL
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)

    # 3. Remove Raw URLs (http://...) if they weren't in a markdown link
    text = re.sub(r'https?://\S+', '', text)

    # 4. Remove Markdown Images ![Alt](URL) -> "" (Remove entirely)
    text = re.sub(r'!\[[^\]]*\]\([^)]+\)', '', text)

    # 5. Remove Markdown Tables
    # Removes lines that look like table separators (| --- | --- |)
    text = re.sub(r'\|?[\s-]+\|[\s-]+\|?', '', text)
    # Removes the pipes | from table rows but keeps the text content
    text = text.replace('|', ' ')

    # 6. Remove Headings (## Header) and Bold/Italic (**, __)
    text = re.sub(r'[#*_\~`>]', '', text)

    # 7. Collapse Multiple Newlines/Spaces
    text = re.sub(r'\n+', '\n', text)
    text = re.sub(r'\s+', ' ', text)

    return text.strip()


def limit_markdown_tables(text: str, max_rows=50, keep_rows=50) -> str:
    """
    Scans a string for Markdown tables. If a table has more than `max_rows` data rows,
    it truncates it to `keep_rows`.
    """
    lines = text.split('\n')
    new_lines = []
    table_buffer = []
    in_table = False

    def is_table_row(line):
        # Basic check for a pipe-table row
        s = line.strip()
        return s.startswith('|') and s.endswith('|')

    def flush_table(buffer):
        if not buffer:
            return []

        # Valid table needs at least Header + Separator
        if len(buffer) < 2:
            return buffer

        # Validate the second row looks like a separator (| -- | -- |)
        separator = buffer[1].strip()
        if not set(separator).issubset(set("|- :|")):
            return buffer

        # Split into components
        header = buffer[0]
        sep_row = buffer[1]
        data_rows = buffer[2:]

        # Apply Truncation Logic
        if len(data_rows) > max_rows:
            data_rows = data_rows[:keep_rows]

            # Optional: Add a row indicating truncation
            # Count columns based on the separator pipes
            col_count = sep_row.count('|') - 1
            if col_count > 0:
                trunc_row = "|" + "|".join([" ... "] * col_count) + "|"
                data_rows.append(trunc_row)

        return [header, sep_row] + data_rows

    for line in lines:
        if is_table_row(line):
            in_table = True
            table_buffer.append(line)
        else:
            if in_table:
                # End of table detected, process and flush
                new_lines.extend(flush_table(table_buffer))
                table_buffer = []
                in_table = False
            new_lines.append(line)

    # Handle case where text ends with a table
    if in_table:
        new_lines.extend(flush_table(table_buffer))

    return '\n'.join(new_lines)

def fix_markdown_spacing(text: str) -> str:
    text = re.sub(r'\n(📢|🗓️|📌|📝|🌐)', r'\n\n\1', text)
    return text