"""
utils/export.py
Export final blog markdown → PDF and DOCX with images
"""
import re
from pathlib import Path


# ─────────────────────────────────────────────
# DOCX Export with Images (python-docx)
# ─────────────────────────────────────────────
def export_docx(markdown_text: str, output_path: Path, title: str = "Blog Post") -> Path:
    """
    Convert markdown to .docx file with images.
    pip install python-docx
    """
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        raise ImportError("Run: pip install python-docx")

    doc = Document()
    doc.core_properties.title = title

    lines = markdown_text.split("\n")
    i = 0
    
    while i < len(lines):
        line = lines[i]

        # H1
        if line.startswith("# "):
            p = doc.add_heading(line[2:].strip(), level=1)
            if p.runs:
                p.runs[0].font.color.rgb = RGBColor(0x1A, 0x1A, 0x2E)

        # H2
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)

        # H3
        elif line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)

        # Code block
        elif line.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code_lines.append(lines[i])
                i += 1
            p = doc.add_paragraph("\n".join(code_lines))
            p.style = "No Spacing"
            for run in p.runs:
                run.font.name = "Courier New"
                run.font.size = Pt(9)
                run.font.color.rgb = RGBColor(0x2D, 0x2D, 0x2D)

        # ✅ IMAGE - Fixed: Add actual image to DOCX
        elif re.match(r"!\[.*?\]\(.*?\)", line):
            match = re.search(r"!\[(.*?)\]\((.*?)\)", line)
            if match:
                alt_text = match.group(1) or "Image"
                img_path = match.group(2)
                
                print(f"📸 DOCX: Looking for image: {img_path}")
                
                # Try multiple locations
                img_file = None
                
                # 1. Try the path as-is
                if Path(img_path).exists():
                    img_file = Path(img_path)
                    print(f"✅ Found at: {img_path}")
                
                # 2. Try in output/images folder
                if not img_file:
                    alt_path = Path("output/images") / Path(img_path).name
                    if alt_path.exists():
                        img_file = alt_path
                        print(f"✅ Found at: {alt_path}")
                
                # 3. Try in images folder
                if not img_file:
                    alt_path = Path("images") / Path(img_path).name
                    if alt_path.exists():
                        img_file = alt_path
                        print(f"✅ Found at: {alt_path}")
                
                # 4. Try in current directory
                if not img_file:
                    alt_path = Path(Path(img_path).name)
                    if alt_path.exists():
                        img_file = alt_path
                        print(f"✅ Found at: {alt_path}")
                
                if img_file and img_file.exists():
                    try:
                        # Add image to document
                        p = doc.add_paragraph()
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        run = p.add_run()
                        run.add_picture(str(img_file), width=Inches(5.5))
                        print(f"✅ Image added to DOCX: {img_file.name}")
                        
                        # Add caption if alt text exists
                        if alt_text and alt_text != "figure":
                            caption_p = doc.add_paragraph(alt_text)
                            caption_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            for run in caption_p.runs:
                                run.font.italic = True
                                run.font.size = Pt(10)
                                run.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
                    except Exception as e:
                        print(f"⚠️ Could not add image {img_path}: {e}")
                        doc.add_paragraph(f"[Image: {alt_text}]")
                else:
                    print(f"❌ Image not found: {img_path}")
                    doc.add_paragraph(f"[Image not found: {alt_text}]")

        # Bullet point
        elif line.startswith("- ") or line.startswith("* "):
            doc.add_paragraph(line[2:].strip(), style="List Bullet")

        # Numbered list
        elif re.match(r"^\d+\. ", line):
            text = re.sub(r"^\d+\. ", "", line).strip()
            doc.add_paragraph(text, style="List Number")

        # Blockquote
        elif line.startswith("> "):
            p = doc.add_paragraph(line[2:].strip())
            p.paragraph_format.left_indent = Inches(0.5)
            for run in p.runs:
                run.italic = True

        # Horizontal rule
        elif line.strip() == "---":
            doc.add_paragraph("─" * 60)

        # Normal paragraph
        elif line.strip():
            clean = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
            clean = re.sub(r"\*(.*?)\*", r"\1", clean)
            clean = re.sub(r"`(.*?)`", r"\1", clean)
            doc.add_paragraph(clean.strip())

        i += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    print(f"✅ DOCX saved with images: {output_path}")
    return output_path

# ─────────────────────────────────────────────
# PDF Export with Images (fpdf2) - FIXED
# ─────────────────────────────────────────────
def export_pdf(markdown_text: str, output_path: Path, title: str = "Blog Post") -> Path:
    """
    Convert markdown to PDF with images using fpdf2.
    pip install fpdf2
    """
    try:
        from fpdf import FPDF
    except ImportError:
        raise ImportError("Run: pip install fpdf2")

    class BlogPDF(FPDF):
        def header(self):
            pass

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(150, 150, 150)
            self.cell(0, 10, f"Page {self.page_no()}", align="C")

    pdf = BlogPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_margins(20, 20, 20)

    # ✅ FIX 1: Clean title from markdown characters
    clean_title = re.sub(r'[#*_`]', '', title).strip()
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(26, 26, 46)
    pdf.multi_cell(0, 15, clean_title, align="C")
    pdf.ln(10)

    lines = markdown_text.split("\n")

    for line in lines:
        line_stripped = line.strip()

        if not line_stripped:
            pdf.ln(3)
            continue

        # H1
        if line.startswith("# "):
            pdf.set_font("Helvetica", "B", 22)
            pdf.set_text_color(26, 26, 46)
            clean_text = re.sub(r'[#*_`]', '', line[2:]).strip()
            pdf.multi_cell(0, 12, clean_text)
            pdf.ln(4)

        # H2
        elif line.startswith("## "):
            pdf.set_font("Helvetica", "B", 16)
            pdf.set_text_color(30, 80, 160)
            clean_text = re.sub(r'[#*_`]', '', line[3:]).strip()
            pdf.multi_cell(0, 10, clean_text)
            pdf.ln(2)

        # H3
        elif line.startswith("### "):
            pdf.set_font("Helvetica", "B", 13)
            pdf.set_text_color(50, 50, 50)
            clean_text = re.sub(r'[#*_`]', '', line[4:]).strip()
            pdf.multi_cell(0, 8, clean_text)
            pdf.ln(1)

        # ✅ IMAGE - Fixed: Add actual image to PDF
        elif re.match(r"!\[.*?\]\(.*?\)", line):
            match = re.search(r"!\[(.*?)\]\((.*?)\)", line)
            if match:
                alt_text = match.group(1) or "Image"
                img_path = match.group(2)
                
                print(f"📸 PDF: Looking for image: {img_path}")
                
                # Try multiple locations
                img_file = None
                
                # 1. Try the path as-is
                if Path(img_path).exists():
                    img_file = Path(img_path)
                    print(f"✅ Found at: {img_path}")
                
                # 2. Try in output/images folder
                if not img_file:
                    alt_path = Path("output/images") / Path(img_path).name
                    if alt_path.exists():
                        img_file = alt_path
                        print(f"✅ Found at: {alt_path}")
                
                # 3. Try in images folder
                if not img_file:
                    alt_path = Path("images") / Path(img_path).name
                    if alt_path.exists():
                        img_file = alt_path
                        print(f"✅ Found at: {alt_path}")
                
                # 4. Try in current directory
                if not img_file:
                    alt_path = Path(Path(img_path).name)
                    if alt_path.exists():
                        img_file = alt_path
                        print(f"✅ Found at: {alt_path}")
                
                if img_file and img_file.exists():
                    try:
                        pdf.ln(3)
                        # ✅ FIX 2: Reduced image width from 180 to 160
                        pdf.image(str(img_file), w=160)
                        pdf.ln(2)
                        print(f"✅ Image added to PDF: {img_file.name}")
                        
                        # Add caption
                        if alt_text and alt_text != "figure":
                            pdf.set_font("Helvetica", "I", 10)
                            pdf.set_text_color(120, 120, 120)
                            pdf.cell(0, 6, alt_text, align="C")
                            pdf.ln(4)
                    except Exception as e:
                        print(f"⚠️ Could not add image {img_path}: {e}")
                        pdf.set_font("Helvetica", "I", 10)
                        pdf.set_text_color(150, 150, 150)
                        pdf.cell(0, 6, f"[Image: {alt_text}]", align="C")
                        pdf.ln(4)
                else:
                    print(f"❌ Image not found: {img_path}")
                    pdf.set_font("Helvetica", "I", 10)
                    pdf.set_text_color(150, 150, 150)
                    pdf.cell(0, 6, f"[Image not found: {alt_text}]", align="C")
                    pdf.ln(4)

        # Code block start/end (skip markers)
        elif line.startswith("```"):
            continue

        # ✅ FIX 3: Bullet - Changed from "•" to "-" to avoid Unicode issues
        elif line.startswith("- ") or line.startswith("* "):
            pdf.set_font("Helvetica", "", 11)
            pdf.set_text_color(40, 40, 40)
            text = "  - " + line[2:].strip()  # Changed "•" to "-"
            text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
            text = re.sub(r"\*(.*?)\*", r"\1", text)
            text = re.sub(r"`(.*?)`", r"\1", text)
            pdf.multi_cell(0, 7, text)

        # Blockquote
        elif line.startswith("> "):
            pdf.set_font("Helvetica", "I", 11)
            pdf.set_text_color(80, 80, 80)
            pdf.set_x(30)
            clean_text = re.sub(r'[*_`]', '', line[2:]).strip()
            pdf.multi_cell(0, 7, clean_text)

        # Normal text
        else:
            pdf.set_font("Helvetica", "", 11)
            pdf.set_text_color(40, 40, 40)
            clean = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
            clean = re.sub(r"\*(.*?)\*", r"\1", clean)
            clean = re.sub(r"`(.*?)`", r"\1", clean)
            clean = re.sub(r'[#*_`]', '', clean)
            pdf.multi_cell(0, 7, clean.strip())

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))
    print(f"✅ PDF saved with images: {output_path}")
    return output_path