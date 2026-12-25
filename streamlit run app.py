pip install streamlit openaipip 
streamlit run app.py
import streamlit as st
import requests
import io
import re
from openai import OpenAI
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.units import cm
from PIL import Image

st.set_page_config(page_title="AI Novel Generator Pro", page_icon="📚", layout="wide")

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0f0c29 0%, #302b63 50%, #24243e 100%); }
    h1, h2, h3, p, label { color: white !important; }
    .stButton>button, .stDownloadButton>button {
        background: linear-gradient(90deg, #ff416c, #ff4b2b) !important;
        color: white !important; border: none !important; border-radius: 12px !important;
        padding: 12px 24px !important; font-weight: bold !important; width: 100%;
    }
    .stTextInput input, .stTextArea textarea {
        border-radius: 12px !important; background: rgba(255,255,255,0.95) !important; color: black !important;
    }
    [data-testid="stSidebar"] { background: rgba(0,0,0,0.35); }
</style>
""", unsafe_allow_html=True)

# Session State
for key in ["judul", "outline", "novel", "cover_url", "cover_bytes"]:
    if key not in st.session_state:
        st.session_state[key] = "" if key != "cover_bytes" else None

st.title("📚 AI Novel Generator Pro")
st.caption("Prompt awal → Cover AI → Novel utuh → PDF siap terbit | by CodingXOndev")

with st.sidebar:
    st.header("⚙️ Pengaturan")
    api_key = st.text_input("OpenAI API Key", type="password", placeholder="sk-...", help="Tidak disimpan, hanya untuk sesi ini")
    model = st.selectbox("Model Teks", ["gpt-4o-mini", "gpt-4o"])
    genre = st.selectbox("Genre", ["Fantasi", "Romance", "Horor", "Sci-Fi", "Misteri", "Action", "Drama", "Slice of Life"])
    bahasa = st.selectbox("Bahasa", ["Indonesia", "English"])
    gaya = st.selectbox("Gaya Penulisan", ["Novel Populer", "Wattpad Style", "Sastra Puitis", "Gelap & Serius", "Ringan & Lucu"])
    jumlah_bab = st.slider("Jumlah Bab", 3, 15, 5)
    kata_per_bab = st.slider("Target Kata / Bab", 500, 1500, 800, step=100)
    style_cover = st.selectbox("Style Cover", ["Cinematic Realistic", "Anime", "Digital Painting", "Dark Fantasy", "Minimalist Elegant", "Watercolor"])

prompt_awal = st.text_area("✍️ Prompt Awal Novel", height=120,
    placeholder="Contoh: Gadis penjaga perpustakaan menemukan buku yang bisa mengubah masa lalu, tapi setiap halaman menghapus satu ingatannya...")
judul_manual = st.text_input("Judul Novel (opsional)")
nama_penulis = st.text_input("Nama Penulis di Cover", value="CodingXOndev")

def ai_text(client, system, user):
    res = client.chat.completions.create(model=model, temperature=0.9,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
    return res.choices[0].message.content.strip()

def buat_cover(client, judul, sinopsis):
    prompt_cover = f"""Professional book cover design, {style_cover} style, genre {genre}.
    Story concept: {sinopsis[:500]}
    Main visual focus, dramatic lighting, high detail, portrait orientation,
    NO text, NO letters, NO words, NO title on image, clean composition with empty space at top for title."""
    res = client.images.generate(model="dall-e-3", prompt=prompt_cover, size="1024x1792", quality="standard", n=1)
    url = res.data[0].url
    img_bytes = requests.get(url, timeout=30).content
    return url, img_bytes

def buat_pdf(judul, penulis, isi, cover_bytes):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=2*cm, bottomMargin=2*cm, leftMargin=2.5*cm, rightMargin=2.5*cm)
    styles = getSampleStyleSheet()
    s_judul = ParagraphStyle('Judul', parent=styles['Title'], fontSize=28, leading=34, alignment=TA_CENTER)
    s_penulis = ParagraphStyle('Penulis', parent=styles['Normal'], fontSize=14, alignment=TA_CENTER)
    s_isi = ParagraphStyle('Isi', parent=styles['Normal'], fontSize=11, leading=17, alignment=TA_JUSTIFY, spaceAfter=10)
    s_bab = ParagraphStyle('Bab', parent=styles['Heading1'], fontSize=18, alignment=TA_CENTER, spaceBefore=20, spaceAfter=20)
    
    story = []
    if cover_bytes:
        img = Image.open(io.BytesIO(cover_bytes))
        img_path = "/tmp/cover.jpg"
        img.convert("RGB").save(img_path)
        story.append(RLImage(img_path, width=14*cm, height=24.5*cm))
        story.append(PageBreak())
    
    story += [Spacer(1, 4*cm), Paragraph(judul, s_judul), Spacer(1, 1*cm),
              Paragraph(f"oleh {penulis}", s_penulis), PageBreak()]
    
    for paragraf in isi.split("\n"):
        paragraf = paragraf.strip()
        if not paragraf or paragraf == "---":
            continue
        teks = paragraf.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if re.match(r'^(BAB|Bab|CHAPTER)\s+\d+', paragraf) or paragraf.startswith("#"):
            story.append(Paragraph(teks.replace("#", "").strip(), s_bab))
        else:
            story.append(Paragraph(teks, s_isi))
    
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()

col1, col2 = st.columns(2)
with col1:
    btn_generate = st.button("🚀 Generate Novel + Cover")
with col2:
    btn_cover_saja = st.button("🎨 Generate Ulang Cover Saja")

if btn_generate or btn_cover_saja:
    if not api_key:
        st.error("Masukkan OpenAI API Key di sidebar dulu, bos-tuan besar.")
        st.stop()
    if not prompt_awal and not st.session_state.outline:
        st.error("Prompt awal jangan kosong.")
        st.stop()

    client = OpenAI(api_key=api_key)
    system = f"Kamu penulis novel profesional genre {genre}, gaya {gaya}, bahasa {bahasa}. Detail, dialog hidup, emosi kuat."

    try:
        if btn_generate:
            with st.spinner("Membuat judul, sinopsis & outline..."):
                outline = ai_text(client, system, f"""Dari ide: {prompt_awal}
                Judul: {judul_manual or 'buatkan judul menarik'}
                Format WAJIB:
                JUDUL: [judul]
                SINOPSIS: [1 paragraf]
                TOKOH: [nama, umur, sifat tokoh utama]
                OUTLINE:
                Bab 1 - [judul bab]: [ringkasan]
                ... sampai Bab {jumlah_bab}""")
                st.session_state.outline = outline
                m = re.search(r'JUDUL:\s*(.+)', outline)
                st.session_state.judul = judul_manual or (m.group(1).strip() if m else "Novel Tanpa Judul")

            with st.spinner("AI melukis cover novel..."):
                st.session_state.cover_url, st.session_state.cover_bytes = buat_cover(client, st.session_state.judul, st.session_state.outline)

            full = st.session_state.outline + "\n\n---\n\n"
            progress = st.progress(0, text="Menulis novel...")
            for bab in range(1, jumlah_bab + 1):
                isi = ai_text(client, system, f"""Outline:\n{st.session_state.outline}\n
                Tulis BAB {bab} saja, minimal {kata_per_bab} kata, ada dialog & cliffhanger di akhir.
                Mulai dengan 'Bab {bab} - [Judul Bab]'. Lanjutan dari: {full[-2000:]}""")
                full += isi + "\n\n---\n\n"
                progress.progress(bab / jumlah_bab, text=f"Bab {bab}/{jumlah_bab} selesai")
            st.session_state.novel = full
            st.success("Selesai, bos-tuan besar!")

        elif btn_cover_saja and st.session_state.outline:
            with st.spinner("Generate cover baru..."):
                st.session_state.cover_url, st.session_state.cover_bytes = buat_cover(client, st.session_state.judul, st.session_state.outline)
            st.success("Cover baru jadi!")

    except Exception as e:
        st.error(f"Terjadi error: {e}")

# Tampilan Hasil
if st.session_state.cover_bytes or st.session_state.novel:
    st.divider()
    kiri, kanan = st.columns([1, 2])
    with kiri:
        if st.session_state.cover_bytes:
            st.image(st.session_state.cover_bytes, caption=f"{st.session_state.judul} - {nama_penulis}", use_container_width=True)
            st.download_button("⬇️ Download Cover JPG", st.session_state.cover_bytes, "cover_novel.jpg", "image/jpeg")
    with kanan:
        if st.session_state.outline:
            st.subheader("📋 Konsep & Outline")
            st.write(st.session_state.outline)
    
    if st.session_state.novel:
        st.subheader("📖 Isi Novel")
        st.write(st.session_state.novel)
        c1, c2 = st.columns(2)
        with c1:
            st.download_button("⬇️ Download TXT", st.session_state.novel, "novel.txt", "text/plain")
        with c2:
            pdf = buat_pdf(st.session_state.judul, nama_penulis, st.session_state.novel, st.session_state.cover_bytes)
            st.download_button("⬇️ Download PDF Siap Terbit", pdf, "novel.pdf", "application/pdf")
