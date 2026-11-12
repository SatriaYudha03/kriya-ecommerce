#!/usr/bin/env python3
"""Rapikan data katalog: 34 produk placeholder -> produk lengkap, dan perbaiki
cacat kecil di 60 produk seed asli.

Tahap (jalankan berurutan, semuanya idempoten):
    python data/scripts/fix_catalog_data.py sql      # update DB lewat psql (satu transaksi)
    python data/scripts/fix_catalog_data.py images   # Pexels -> Storage -> product_images

Butuh .env di root repo: SUPABASE_DB_URL, PEXELS_API_KEY,
NEXT_PUBLIC_SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY. Hanya stdlib + psql.
"""

import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parent.parent.parent
CREDITS_FILE = ROOT / "data" / "seed" / "image_credits.md"
BUCKET = "products"
IMAGES_PER_PRODUCT = 3


class Material(TypedDict):
    en: str
    id: str
    term: str


MATERIALS: dict[str, Material] = {
    "pine": {"en": "pine wood", "id": "kayu pinus", "term": "pine-wood"},
    "teak": {"en": "teak wood", "id": "kayu jati", "term": "teak-wood"},
    "mahogany": {"en": "mahogany", "id": "kayu mahoni", "term": "mahogany"},
    "steel": {"en": "steel", "id": "baja", "term": "steel"},
    "mdf": {"en": "laminated MDF", "id": "MDF laminasi", "term": "laminated-mdf"},
    "rattan": {"en": "rattan", "id": "rotan", "term": "rattan"},
    "fabric": {"en": "polyester fabric", "id": "kain poliester", "term": "polyester-fabric"},
    "leather": {"en": "synthetic leather", "id": "kulit sintetis", "term": "synthetic-leather"},
    "glass": {"en": "tempered glass", "id": "kaca tempered", "term": "tempered-glass"},
    "marble": {"en": "synthetic marble", "id": "marmer sintetis", "term": "synthetic-marble"},
}

# color -> (kode SKU, nama Indonesia)
COLORS: dict[str, tuple[str, str]] = {
    "natural": ("NAT", "natural"),
    "grey": ("GRY", "abu-abu"),
    "black": ("BLK", "hitam"),
    "cream": ("CRM", "krem"),
    "white": ("WHT", "putih"),
    "oak": ("OAK", "oak"),
    "walnut": ("WNT", "walnut"),
}


class Spec(TypedDict):
    old_name: str  # nama placeholder di DB (kunci pencocokan)
    slug: str
    code: str  # kata Nusantara kapital (juga prefix SKU)
    kind: str  # kode jenis untuk SKU
    name_en: str
    name_id: str
    category: str
    materials: list[str]
    dims: tuple[int, int, int]  # lebar, kedalaman, tinggi (cm)
    weight: float
    price: int
    colors: list[str]
    desc_en: str
    desc_id: str
    short_en: str
    short_id: str
    query: str  # kata kunci pencarian foto


SPECS: list[Spec] = [
    # ---- Living room ----
    {"old_name": "Modern Leather Sofa", "slug": "saka-leather-sofa", "code": "SAKA", "kind": "SFA",
     "name_en": "SAKA leather sofa", "name_id": "Sofa kulit SAKA", "category": "living-room",
     "materials": ["leather", "pine"], "dims": (200, 90, 82), "weight": 42.0, "price": 5400000,
     "colors": ["black", "cream"],
     "desc_en": "Three-seater sofa upholstered in soft synthetic leather over a solid pine frame. High-resilience foam keeps the seat comfortable for long evenings.",
     "desc_id": "Sofa tiga dudukan berlapis kulit sintetis lembut dengan rangka kayu pinus solid. Busa berdaya pegas tinggi menjaga dudukan tetap nyaman untuk bersantai lama.",
     "short_en": "Three-seater sofa in synthetic leather with a solid pine frame.",
     "short_id": "Sofa tiga dudukan kulit sintetis dengan rangka pinus solid.",
     "query": "leather sofa living room"},
    {"old_name": "Fabric Loveseat", "slug": "asri-loveseat", "code": "ASRI", "kind": "LVS",
     "name_en": "ASRI loveseat", "name_id": "Sofa dua dudukan ASRI", "category": "living-room",
     "materials": ["fabric", "pine"], "dims": (140, 80, 80), "weight": 24.0, "price": 3200000,
     "colors": ["grey", "cream", "natural"],
     "desc_en": "Two-seater loveseat with a soft polyester cover and a sturdy pine frame. Compact enough for small apartments and reading corners.",
     "desc_id": "Sofa dua dudukan dengan sarung kain poliester lembut dan rangka pinus kokoh. Ukurannya ringkas, cocok untuk apartemen kecil dan sudut baca.",
     "short_en": "Compact two-seater loveseat in soft polyester fabric.",
     "short_id": "Sofa dua dudukan ringkas berbahan kain poliester lembut.",
     "query": "loveseat sofa fabric"},
    {"old_name": "Wooden Bookshelf", "slug": "lera-bookshelf", "code": "LERA", "kind": "BKS",
     "name_en": "LERA bookshelf", "name_id": "Rak buku LERA", "category": "living-room",
     "materials": ["pine"], "dims": (90, 32, 200), "weight": 27.0, "price": 1850000,
     "colors": ["natural", "white"],
     "desc_en": "Five-tier open bookshelf in solid pine with a back brace for stability. Holds books, plants and decor without crowding the room.",
     "desc_id": "Rak buku terbuka lima tingkat dari kayu pinus solid dengan penyangga belakang agar stabil. Muat buku, tanaman, dan dekorasi tanpa membuat ruangan sesak.",
     "short_en": "Five-tier open bookshelf in solid pine.",
     "short_id": "Rak buku terbuka lima tingkat dari kayu pinus solid.",
     "query": "wooden bookshelf"},
    {"old_name": "Scandinavian Armchair", "slug": "bahu-armchair", "code": "BAHU", "kind": "ARM",
     "name_en": "BAHU armchair", "name_id": "Kursi sofa BAHU", "category": "living-room",
     "materials": ["fabric", "pine"], "dims": (72, 78, 84), "weight": 11.0, "price": 1950000,
     "colors": ["grey", "cream", "black"],
     "desc_en": "Armchair with slim angled pine legs and a deep, fabric-covered seat. A light Scandinavian-style silhouette that fits next to any sofa.",
     "desc_id": "Kursi sofa berkaki pinus ramping miring dengan dudukan dalam berlapis kain. Siluet ringan bergaya Skandinavia yang serasi di samping sofa apa pun.",
     "short_en": "Scandinavian-style armchair with slim pine legs.",
     "short_id": "Kursi sofa bergaya Skandinavia dengan kaki pinus ramping.",
     "query": "scandinavian armchair"},
    {"old_name": "Minimalist Coffee Table", "slug": "sela-coffee-table", "code": "SELA", "kind": "CFT",
     "name_en": "SELA coffee table", "name_id": "Meja kopi SELA", "category": "living-room",
     "materials": ["teak", "steel"], "dims": (110, 60, 40), "weight": 14.0, "price": 1650000,
     "colors": ["natural", "black"],
     "desc_en": "Low coffee table with a teak top and slim steel legs. A clean, open design that keeps the living room feeling spacious.",
     "desc_id": "Meja kopi rendah dengan permukaan kayu jati dan kaki baja ramping. Desain bersih dan terbuka yang menjaga ruang keluarga tetap terasa lega.",
     "short_en": "Low teak-top coffee table with slim steel legs.",
     "short_id": "Meja kopi rendah berpermukaan jati dengan kaki baja ramping.",
     "query": "minimalist wooden coffee table"},
    {"old_name": "Classic TV Stand", "slug": "lawa-tv-stand", "code": "LAWA", "kind": "TVS",
     "name_en": "LAWA TV stand", "name_id": "Rak TV LAWA", "category": "living-room",
     "materials": ["mdf", "steel"], "dims": (160, 40, 52), "weight": 30.0, "price": 2150000,
     "colors": ["walnut", "white"],
     "desc_en": "TV stand in laminated MDF with two closed cabinets and an open shelf for a console. Rear cut-outs keep cables tidy.",
     "desc_id": "Rak TV dari MDF laminasi dengan dua kabinet tertutup dan rak terbuka untuk konsol. Lubang di bagian belakang menjaga kabel tetap rapi.",
     "short_en": "TV stand with two cabinets, an open shelf and cable cut-outs.",
     "short_id": "Rak TV dengan dua kabinet, rak terbuka, dan lubang kabel.",
     "query": "tv stand cabinet living room"},
    {"old_name": "Lounge Chair", "slug": "santai-lounge-chair", "code": "SANTAI", "kind": "LNG",
     "name_en": "SANTAI lounge chair", "name_id": "Kursi santai SANTAI", "category": "living-room",
     "materials": ["fabric", "steel"], "dims": (68, 82, 90), "weight": 12.5, "price": 2250000,
     "colors": ["cream", "grey"],
     "desc_en": "Reclined lounge chair with a padded fabric seat on a powder-coated steel frame. Made for reading and unwinding.",
     "desc_id": "Kursi santai bersandar dengan dudukan berbantalan kain di atas rangka baja berlapis cat bubuk. Dibuat untuk membaca dan bersantai.",
     "short_en": "Padded lounge chair on a powder-coated steel frame.",
     "short_id": "Kursi santai berbantalan dengan rangka baja berlapis cat bubuk.",
     "query": "lounge chair living room"},
    {"old_name": "Glass Center Table", "slug": "bening-center-table", "code": "BENING", "kind": "CTR",
     "name_en": "BENING center table", "name_id": "Meja tengah BENING", "category": "living-room",
     "materials": ["glass", "steel"], "dims": (100, 60, 42), "weight": 17.0, "price": 1750000,
     "colors": ["black", "natural"],
     "desc_en": "Center table with a tempered glass top and a slim steel frame. The transparent surface lets the rug and floor show through.",
     "desc_id": "Meja tengah dengan permukaan kaca tempered dan rangka baja ramping. Permukaan transparan membiarkan karpet dan lantai tetap terlihat.",
     "short_en": "Tempered glass center table on a slim steel frame.",
     "short_id": "Meja tengah kaca tempered di atas rangka baja ramping.",
     "query": "glass coffee table"},
    # ---- Bedroom ----
    {"old_name": "King Size Oak Bed", "slug": "agung-king-bed", "code": "AGUNG", "kind": "KBD",
     "name_en": "AGUNG king bed", "name_id": "Ranjang king AGUNG", "category": "bedroom",
     "materials": ["pine"], "dims": (190, 210, 95), "weight": 62.0, "price": 6250000,
     "colors": ["oak", "walnut"],
     "desc_en": "King-size bed frame in solid pine with an oak-toned finish and a tall headboard. Slatted base supports a 180 x 200 cm mattress without a box spring.",
     "desc_id": "Rangka ranjang ukuran king dari kayu pinus solid berfinishing warna oak dengan sandaran kepala tinggi. Dasar berbilah menopang kasur 180 x 200 cm tanpa box spring.",
     "short_en": "King-size solid pine bed frame with a tall headboard.",
     "short_id": "Rangka ranjang king dari pinus solid dengan sandaran kepala tinggi.",
     "query": "king size wooden bed bedroom"},
    {"old_name": "Queen Storage Bed", "slug": "lumbung-storage-bed", "code": "LUMBUNG", "kind": "QSB",
     "name_en": "LUMBUNG storage bed", "name_id": "Ranjang penyimpanan LUMBUNG", "category": "bedroom",
     "materials": ["mdf", "pine"], "dims": (165, 210, 100), "weight": 70.0, "price": 5750000,
     "colors": ["grey", "natural"],
     "desc_en": "Queen-size bed with four deep drawers built into the base. Frees up wardrobe space for bedding and seasonal clothes.",
     "desc_id": "Ranjang ukuran queen dengan empat laci dalam di bagian dasar. Menambah ruang simpan untuk sprei dan pakaian musiman.",
     "short_en": "Queen-size bed with four built-in storage drawers.",
     "short_id": "Ranjang queen dengan empat laci penyimpanan terpadu.",
     "query": "storage bed bedroom drawers"},
    {"old_name": "Wooden Nightstand", "slug": "laya-nightstand", "code": "LAYA", "kind": "NST",
     "name_en": "LAYA nightstand", "name_id": "Meja samping tempat tidur LAYA", "category": "bedroom",
     "materials": ["pine"], "dims": (45, 38, 52), "weight": 7.5, "price": 750000,
     "colors": ["natural", "white"],
     "desc_en": "Nightstand in solid pine with one drawer and an open shelf below. Big enough for a lamp, a book and a phone charger.",
     "desc_id": "Meja samping tempat tidur dari kayu pinus solid dengan satu laci dan rak terbuka di bawahnya. Cukup untuk lampu, buku, dan pengisi daya ponsel.",
     "short_en": "Solid pine nightstand with a drawer and open shelf.",
     "short_id": "Meja samping tempat tidur pinus solid dengan laci dan rak terbuka.",
     "query": "wooden nightstand bedroom"},
    {"old_name": "Modern Wardrobe", "slug": "daya-wardrobe", "code": "DAYA", "kind": "WRD",
     "name_en": "DAYA wardrobe", "name_id": "Lemari pakaian DAYA", "category": "bedroom",
     "materials": ["mdf", "steel"], "dims": (120, 55, 200), "weight": 58.0, "price": 3450000,
     "colors": ["white", "walnut"],
     "desc_en": "Two-door wardrobe in laminated MDF with a hanging rail, three shelves and a bottom drawer. Soft-close hinges and steel handles.",
     "desc_id": "Lemari pakaian dua pintu dari MDF laminasi dengan batang gantung, tiga rak, dan satu laci bawah. Engsel soft-close dan handel baja.",
     "short_en": "Two-door wardrobe with hanging rail, shelves and a drawer.",
     "short_id": "Lemari dua pintu dengan batang gantung, rak, dan laci.",
     "query": "wardrobe bedroom closet"},
    {"old_name": "Upholstered Headboard Bed", "slug": "restu-upholstered-bed", "code": "RESTU", "kind": "UHB",
     "name_en": "RESTU upholstered bed", "name_id": "Ranjang sandaran empuk RESTU", "category": "bedroom",
     "materials": ["fabric", "pine"], "dims": (165, 210, 110), "weight": 55.0, "price": 4950000,
     "colors": ["grey", "cream"],
     "desc_en": "Queen-size bed with a padded, fabric-covered headboard and a pine frame. Comfortable to lean against when reading in bed.",
     "desc_id": "Ranjang ukuran queen dengan sandaran kepala empuk berlapis kain dan rangka pinus. Nyaman untuk bersandar saat membaca di tempat tidur.",
     "short_en": "Queen-size bed with a padded fabric headboard.",
     "short_id": "Ranjang queen dengan sandaran kepala empuk berlapis kain.",
     "query": "upholstered headboard bed"},
    {"old_name": "Bedroom Dresser", "slug": "laman-dresser", "code": "LAMAN", "kind": "DRS",
     "name_en": "LAMAN dresser", "name_id": "Lemari laci LAMAN", "category": "bedroom",
     "materials": ["pine", "steel"], "dims": (110, 45, 85), "weight": 32.0, "price": 2750000,
     "colors": ["natural", "grey"],
     "desc_en": "Dresser with five smooth-gliding drawers in pine with steel pulls. The wide top fits a mirror or a few frames.",
     "desc_id": "Lemari laci dengan lima laci geser halus dari kayu pinus dan tarikan baja. Permukaan atasnya yang lebar muat cermin atau beberapa bingkai foto.",
     "short_en": "Five-drawer pine dresser with steel pulls.",
     "short_id": "Lemari laci pinus lima laci dengan tarikan baja.",
     "query": "wooden dresser bedroom"},
    {"old_name": "Compact Bedside Table", "slug": "kecil-bedside-table", "code": "KECIL", "kind": "BST",
     "name_en": "KECIL bedside table", "name_id": "Meja samping ranjang KECIL", "category": "bedroom",
     "materials": ["pine", "steel"], "dims": (35, 35, 55), "weight": 4.5, "price": 520000,
     "colors": ["white", "natural", "black"],
     "desc_en": "Slim bedside table with a pine top and steel legs. Small enough to fit beside a narrow bed.",
     "desc_id": "Meja samping ranjang ramping dengan permukaan pinus dan kaki baja. Cukup kecil untuk ditempatkan di samping ranjang sempit.",
     "short_en": "Slim bedside table with a pine top and steel legs.",
     "short_id": "Meja samping ranjang ramping dengan permukaan pinus dan kaki baja.",
     "query": "bedside table small"},
    {"old_name": "Sliding Door Wardrobe", "slug": "geser-sliding-wardrobe", "code": "GESER", "kind": "SLW",
     "name_en": "GESER sliding wardrobe", "name_id": "Lemari pintu geser GESER", "category": "bedroom",
     "materials": ["mdf", "steel", "glass"], "dims": (180, 60, 210), "weight": 85.0, "price": 4750000,
     "colors": ["white", "walnut"],
     "desc_en": "Three-door wardrobe with sliding doors that need no swing space. A mirrored center door, two hanging sections and adjustable shelves.",
     "desc_id": "Lemari tiga pintu geser yang tidak memerlukan ruang ayun. Pintu tengah bercermin, dua bagian gantung, dan rak yang bisa diatur.",
     "short_en": "Three-door sliding wardrobe with a mirrored center door.",
     "short_id": "Lemari tiga pintu geser dengan pintu tengah bercermin.",
     "query": "sliding door wardrobe"},
    {"old_name": "Platform Bed Frame", "slug": "datar-platform-bed", "code": "DATAR", "kind": "PBF",
     "name_en": "DATAR platform bed", "name_id": "Ranjang datar DATAR", "category": "bedroom",
     "materials": ["pine"], "dims": (160, 205, 35), "weight": 36.0, "price": 3150000,
     "colors": ["natural", "walnut"],
     "desc_en": "Low platform bed frame in solid pine with built-in slats. No box spring needed and a clean, minimal profile.",
     "desc_id": "Rangka ranjang rendah dari kayu pinus solid dengan bilah terpadu. Tanpa box spring dan berprofil minimalis.",
     "short_en": "Low solid pine platform bed with built-in slats.",
     "short_id": "Ranjang rendah pinus solid dengan bilah terpadu.",
     "query": "platform bed minimalist"},
    # ---- Workspace ----
    {"old_name": "Mesh Task Chair", "slug": "jaring-task-chair", "code": "JARING", "kind": "TSC",
     "name_en": "JARING task chair", "name_id": "Kursi kerja JARING", "category": "workspace",
     "materials": ["fabric", "steel"], "dims": (60, 60, 95), "weight": 9.5, "price": 1250000,
     "colors": ["black", "grey"],
     "desc_en": "Task chair with a breathable mesh back, height-adjustable seat and smooth-rolling casters. Keeps you cool through long work days.",
     "desc_id": "Kursi kerja dengan sandaran jaring yang bersirkulasi udara, dudukan yang tinggi-nya bisa diatur, dan roda yang bergulir halus. Menjaga tetap sejuk sepanjang hari kerja.",
     "short_en": "Mesh-back task chair with adjustable height.",
     "short_id": "Kursi kerja bersandaran jaring dengan tinggi dapat diatur.",
     "query": "mesh office chair"},
    {"old_name": "Ergonomic Office Chair", "slug": "prima-office-chair", "code": "PRIMA", "kind": "EOC",
     "name_en": "PRIMA office chair", "name_id": "Kursi kantor PRIMA", "category": "workspace",
     "materials": ["fabric", "steel"], "dims": (65, 65, 115), "weight": 15.0, "price": 2450000,
     "colors": ["black", "grey"],
     "desc_en": "Ergonomic office chair with lumbar support, adjustable armrests and a tilt mechanism. Designed for full-day sitting.",
     "desc_id": "Kursi kantor ergonomis dengan penyangga pinggang, sandaran tangan yang bisa diatur, dan mekanisme kemiringan. Dirancang untuk duduk seharian.",
     "short_en": "Ergonomic chair with lumbar support and adjustable armrests.",
     "short_id": "Kursi ergonomis dengan penyangga pinggang dan sandaran tangan yang bisa diatur.",
     "query": "ergonomic office chair"},
    {"old_name": "Minimalist Desk", "slug": "polos-desk", "code": "POLOS", "kind": "DSK",
     "name_en": "POLOS desk", "name_id": "Meja kerja POLOS", "category": "workspace",
     "materials": ["mdf", "steel"], "dims": (120, 60, 74), "weight": 17.0, "price": 1350000,
     "colors": ["white", "oak"],
     "desc_en": "Simple desk with a laminated MDF top and a sturdy steel frame. A cable tray underneath keeps wires out of sight.",
     "desc_id": "Meja kerja sederhana dengan permukaan MDF laminasi dan rangka baja kokoh. Baki kabel di bawahnya menyembunyikan kabel.",
     "short_en": "Simple desk with a steel frame and cable tray.",
     "short_id": "Meja kerja sederhana dengan rangka baja dan baki kabel.",
     "query": "minimalist desk workspace"},
    {"old_name": "Adjustable Standing Desk", "slug": "naik-standing-desk", "code": "NAIK", "kind": "STD",
     "name_en": "NAIK standing desk", "name_id": "Meja berdiri NAIK", "category": "workspace",
     "materials": ["mdf", "steel"], "dims": (140, 70, 120), "weight": 36.0, "price": 4200000,
     "colors": ["black", "oak"],
     "desc_en": "Electric height-adjustable desk that moves from 72 to 120 cm. Dual motors, memory presets and a laminated MDF top.",
     "desc_id": "Meja elektrik dengan tinggi yang bisa diatur dari 72 hingga 120 cm. Motor ganda, preset memori, dan permukaan MDF laminasi.",
     "short_en": "Electric standing desk adjustable from 72 to 120 cm.",
     "short_id": "Meja berdiri elektrik dengan tinggi 72 hingga 120 cm.",
     "query": "standing desk office"},
    {"old_name": "Leather Executive Chair", "slug": "wibawa-executive-chair", "code": "WIBAWA", "kind": "EXC",
     "name_en": "WIBAWA executive chair", "name_id": "Kursi direktur WIBAWA", "category": "workspace",
     "materials": ["leather", "steel"], "dims": (68, 70, 118), "weight": 18.0, "price": 3150000,
     "colors": ["black", "cream"],
     "desc_en": "High-back executive chair in padded synthetic leather with a polished steel base. Reclines and locks in position.",
     "desc_id": "Kursi direktur bersandaran tinggi dari kulit sintetis berbantalan dengan dasar baja mengilap. Dapat disandarkan dan dikunci.",
     "short_en": "High-back executive chair in synthetic leather.",
     "short_id": "Kursi direktur bersandaran tinggi berbahan kulit sintetis.",
     "query": "leather executive office chair"},
    {"old_name": "Wooden Study Desk", "slug": "cerdas-study-desk", "code": "CERDAS", "kind": "SDK",
     "name_en": "CERDAS study desk", "name_id": "Meja belajar CERDAS", "category": "workspace",
     "materials": ["pine"], "dims": (110, 55, 75), "weight": 20.0, "price": 1450000,
     "colors": ["natural", "white"],
     "desc_en": "Study desk in solid pine with one drawer and a raised shelf for books. A sturdy choice for homework and home offices.",
     "desc_id": "Meja belajar dari kayu pinus solid dengan satu laci dan rak tinggi untuk buku. Pilihan kokoh untuk mengerjakan tugas dan kantor rumah.",
     "short_en": "Solid pine study desk with a drawer and book shelf.",
     "short_id": "Meja belajar pinus solid dengan laci dan rak buku.",
     "query": "wooden study desk"},
    {"old_name": "Filing Cabinet", "slug": "arsip-filing-cabinet", "code": "ARSIP", "kind": "FLC",
     "name_en": "ARSIP filing cabinet", "name_id": "Lemari arsip ARSIP", "category": "workspace",
     "materials": ["steel"], "dims": (45, 52, 100), "weight": 24.0, "price": 1550000,
     "colors": ["grey", "black"],
     "desc_en": "Three-drawer steel filing cabinet that fits A4 and folio files. Each drawer has full-extension rails and a central lock.",
     "desc_id": "Lemari arsip baja tiga laci yang muat berkas A4 dan folio. Setiap laci memiliki rel buka penuh dan kunci terpusat.",
     "short_en": "Three-drawer steel filing cabinet with a central lock.",
     "short_id": "Lemari arsip baja tiga laci dengan kunci terpusat.",
     "query": "steel filing cabinet office"},
    {"old_name": "Modern Workstation", "slug": "karya-workstation", "code": "KARYA", "kind": "WST",
     "name_en": "KARYA workstation", "name_id": "Meja kerja lengkap KARYA", "category": "workspace",
     "materials": ["mdf", "steel"], "dims": (160, 70, 140), "weight": 45.0, "price": 3250000,
     "colors": ["walnut", "white"],
     "desc_en": "Workstation desk with an integrated shelf unit and monitor riser. Everything you need in one footprint, with room for two screens.",
     "desc_id": "Meja kerja dengan unit rak terpadu dan penyangga monitor. Semua kebutuhan dalam satu area, dengan ruang untuk dua layar.",
     "short_en": "Desk with integrated shelving and a monitor riser.",
     "short_id": "Meja kerja dengan rak terpadu dan penyangga monitor.",
     "query": "home office workstation desk"},
    # ---- Dining room ----
    {"old_name": "Solid Wood Dining Table", "slug": "utama-dining-table", "code": "UTAMA", "kind": "DTB",
     "name_en": "UTAMA dining table", "name_id": "Meja makan UTAMA", "category": "dining-room",
     "materials": ["teak"], "dims": (180, 90, 75), "weight": 48.0, "price": 6500000,
     "colors": ["natural", "walnut"],
     "desc_en": "Rectangular dining table in solid teak that seats six to eight. A hard-wearing oil finish brings out the grain.",
     "desc_id": "Meja makan persegi panjang dari kayu jati solid untuk enam hingga delapan orang. Finishing minyak yang tahan lama menonjolkan serat kayu.",
     "short_en": "Solid teak dining table that seats six to eight.",
     "short_id": "Meja makan jati solid untuk enam hingga delapan orang.",
     "query": "solid wood dining table"},
    {"old_name": "Upholstered Dining Chair", "slug": "sandar-dining-chair", "code": "SANDAR", "kind": "UDC",
     "name_en": "SANDAR dining chair", "name_id": "Kursi makan SANDAR", "category": "dining-room",
     "materials": ["fabric", "pine"], "dims": (46, 55, 92), "weight": 6.5, "price": 650000,
     "colors": ["grey", "cream", "black"],
     "desc_en": "Dining chair with a padded fabric seat and back on pine legs. Comfortable through long meals.",
     "desc_id": "Kursi makan dengan dudukan dan sandaran berbantalan kain di atas kaki pinus. Nyaman untuk makan berlama-lama.",
     "short_en": "Padded fabric dining chair on pine legs.",
     "short_id": "Kursi makan berbantalan kain dengan kaki pinus.",
     "query": "upholstered dining chair"},
    {"old_name": "Marble Top Dining Table", "slug": "marmer-dining-table", "code": "MARMER", "kind": "MDT",
     "name_en": "MARMER dining table", "name_id": "Meja makan MARMER", "category": "dining-room",
     "materials": ["marble", "steel"], "dims": (160, 85, 75), "weight": 62.0, "price": 7250000,
     "colors": ["white", "black"],
     "desc_en": "Dining table with a synthetic marble top on a steel base. Stain-resistant and easy to wipe clean.",
     "desc_id": "Meja makan dengan permukaan marmer sintetis di atas dasar baja. Tahan noda dan mudah dilap.",
     "short_en": "Synthetic marble dining table on a steel base.",
     "short_id": "Meja makan marmer sintetis dengan dasar baja.",
     "query": "marble top dining table"},
    {"old_name": "Rattan Dining Chair", "slug": "anyam-dining-chair", "code": "ANYAM", "kind": "RDC",
     "name_en": "ANYAM rattan dining chair", "name_id": "Kursi makan rotan ANYAM", "category": "dining-room",
     "materials": ["rattan", "teak"], "dims": (48, 54, 85), "weight": 5.5, "price": 850000,
     "colors": ["natural", "black"],
     "desc_en": "Dining chair with a hand-woven rattan back on a teak frame. Light enough to move around easily.",
     "desc_id": "Kursi makan dengan sandaran rotan anyaman tangan pada rangka jati. Cukup ringan untuk dipindah-pindah.",
     "short_en": "Hand-woven rattan dining chair on a teak frame.",
     "short_id": "Kursi makan rotan anyaman tangan dengan rangka jati.",
     "query": "rattan dining chair"},
    {"old_name": "Round Glass Dining Table", "slug": "bulat-round-dining-table", "code": "BULAT", "kind": "RGT",
     "name_en": "BULAT round dining table", "name_id": "Meja makan bulat BULAT", "category": "dining-room",
     "materials": ["glass", "steel"], "dims": (110, 110, 75), "weight": 34.0, "price": 3850000,
     "colors": ["black", "natural"],
     "desc_en": "Round dining table with a tempered glass top on a pedestal steel base. Seats four and suits compact dining areas.",
     "desc_id": "Meja makan bulat dengan permukaan kaca tempered di atas dasar baja pedestal. Untuk empat orang dan cocok untuk ruang makan kecil.",
     "short_en": "Round tempered glass dining table for four.",
     "short_id": "Meja makan bulat kaca tempered untuk empat orang.",
     "query": "round glass dining table"},
    {"old_name": "Wooden Bar Stool", "slug": "tinggi-bar-stool", "code": "TINGGI", "kind": "BRS",
     "name_en": "TINGGI bar stool", "name_id": "Kursi bar TINGGI", "category": "dining-room",
     "materials": ["pine", "steel"], "dims": (40, 40, 75), "weight": 4.5, "price": 550000,
     "colors": ["natural", "black"],
     "desc_en": "Bar stool with a solid pine seat, a steel footrest and a 65 cm seat height. Pairs with kitchen islands and counters.",
     "desc_id": "Kursi bar dengan dudukan pinus solid, pijakan kaki baja, dan tinggi dudukan 65 cm. Serasi dengan pulau dapur dan meja counter.",
     "short_en": "Pine bar stool with a steel footrest, 65 cm seat height.",
     "short_id": "Kursi bar pinus dengan pijakan kaki baja, tinggi dudukan 65 cm.",
     "query": "wooden bar stool"},
    {"old_name": "Extendable Dining Table", "slug": "luas-extendable-table", "code": "LUAS", "kind": "EDT",
     "name_en": "LUAS extendable dining table", "name_id": "Meja makan lipat LUAS", "category": "dining-room",
     "materials": ["mdf", "steel"], "dims": (140, 80, 75), "weight": 40.0, "price": 4350000,
     "colors": ["walnut", "white"],
     "desc_en": "Dining table that extends from 140 to 200 cm with a hidden leaf. Seats four every day and up to eight for guests.",
     "desc_id": "Meja makan yang bisa diperpanjang dari 140 hingga 200 cm dengan papan tambahan tersembunyi. Untuk empat orang sehari-hari dan hingga delapan orang saat ada tamu.",
     "short_en": "Dining table that extends from 140 to 200 cm.",
     "short_id": "Meja makan yang bisa diperpanjang dari 140 hingga 200 cm.",
     "query": "extendable dining table"},
    {"old_name": "Dining Bench", "slug": "duduk-dining-bench", "code": "DUDUK", "kind": "DBN",
     "name_en": "DUDUK dining bench", "name_id": "Bangku makan DUDUK", "category": "dining-room",
     "materials": ["pine"], "dims": (130, 35, 45), "weight": 11.0, "price": 950000,
     "colors": ["natural", "walnut"],
     "desc_en": "Dining bench in solid pine that seats three. Slides fully under the table when not in use.",
     "desc_id": "Bangku makan dari kayu pinus solid untuk tiga orang. Dapat didorong sepenuhnya ke bawah meja saat tidak dipakai.",
     "short_en": "Solid pine dining bench that seats three.",
     "short_id": "Bangku makan pinus solid untuk tiga orang.",
     "query": "wooden dining bench"},
    {"old_name": "Metal Frame Dining Chair", "slug": "baja-dining-chair", "code": "BAJA", "kind": "MDC",
     "name_en": "BAJA dining chair", "name_id": "Kursi makan BAJA", "category": "dining-room",
     "materials": ["steel", "fabric"], "dims": (45, 52, 82), "weight": 5.0, "price": 600000,
     "colors": ["black", "white"],
     "desc_en": "Dining chair with a powder-coated steel frame and a cushioned seat. Stackable and easy to store.",
     "desc_id": "Kursi makan dengan rangka baja berlapis cat bubuk dan dudukan berbantalan. Dapat ditumpuk dan mudah disimpan.",
     "short_en": "Stackable dining chair with a steel frame and cushioned seat.",
     "short_id": "Kursi makan yang dapat ditumpuk dengan rangka baja dan dudukan berbantalan.",
     "query": "metal frame dining chair"},
]


def load_dotenv() -> None:
    env_file = ROOT / ".env"
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        if not os.environ.get(key.strip()):
            os.environ[key.strip()] = value.strip()


def q(value: str) -> str:
    """Literal SQL string (dollar-quoted, aman dari tanda kutip)."""
    return f"$q${value}$q$"


def qj(value: object) -> str:
    return f"{q(json.dumps(value, ensure_ascii=False))}::jsonb"


def variant_price(base: int, color: str) -> int:
    """Walnut sedikit lebih mahal (pola sama dengan produk seed asli)."""
    if color == "walnut":
        return round(base * 1.08 / 50000) * 50000
    return base


def spec_sql(spec: Spec) -> str:
    mats = [MATERIALS[k] for k in spec["materials"]]
    w, d, h = spec["dims"]
    name_i18n = {"en": spec["name_en"], "id": spec["name_id"]}
    desc_i18n = {"en": spec["desc_en"], "id": spec["desc_id"]}
    short_i18n = {"en": spec["short_en"], "id": spec["short_id"]}
    meta_title = {"en": f"{spec['name_en']} | KRIYA", "id": f"{spec['name_id']} | KRIYA"}
    mat_i18n = {"en": [m["en"] for m in mats], "id": [m["id"] for m in mats]}
    out: list[str] = []
    out.append(f"""
update products set
  slug = {q(spec['slug'])}, name = {q(spec['name_en'])}, name_i18n = {qj(name_i18n)},
  description = {q(spec['desc_en'])}, description_i18n = {qj(desc_i18n)},
  short_description_i18n = {qj(short_i18n)},
  meta_title_i18n = {qj(meta_title)}, meta_description_i18n = {qj(short_i18n)},
  materials = {qj([m['en'] for m in mats])}, materials_i18n = {qj(mat_i18n)},
  dimensions = {qj({'width_cm': w, 'depth_cm': d, 'height_cm': h})},
  weight_kg = {spec['weight']}, has_assembly_guide = false,
  published_at = coalesce(published_at, now()), updated_at = now()
where id = (select id from products where name = {q(spec['old_name'])} and slug like 'product-%'
            union select id from products where slug = {q(spec['slug'])} limit 1);""")
    pid = f"(select id from products where slug = {q(spec['slug'])})"
    for pos, color in enumerate(spec["colors"]):
        sku_code, color_id = COLORS[color]
        sku = f"{spec['code']}-{spec['kind']}-{sku_code}"
        price = variant_price(spec["price"], color)
        color_i18n = {"en": color, "id": color_id}
        if pos == 0:
            # varian pertama = varian lama (dipertahankan karena dirujuk order/cart)
            out.append(f"""
update product_variants set sku = {q(sku)}, color = {q(color)}, color_i18n = {qj(color_i18n)},
  price = {price}, position = 0, updated_at = now()
where id = (select id from product_variants where product_id = {pid} order by created_at, sku limit 1);""")
        else:
            stock = 8 + (len(spec["code"]) * 3 + pos * 5) % 18
            out.append(f"""
with ins as (
  insert into product_variants (product_id, sku, color, color_i18n, price, stock, position)
  select {pid}, {q(sku)}, {q(color)}, {qj(color_i18n)}, {price}, {stock}, {pos}
  where not exists (select 1 from product_variants where sku = {q(sku)})
  returning id, stock
)
insert into stock_movements (variant_id, delta, stock_after, reason, note)
select id, stock, stock, 'initial', 'Stok awal (perbaikan katalog)' from ins;""")
    for m in mats:
        out.append(f"""
insert into product_attribute_terms (product_id, term_id)
select {pid}, t.id from attribute_terms t join attributes a on a.id = t.attribute_id
where a.slug = 'material' and t.slug = {q(m['term'])}
on conflict do nothing;""")
    return "\n".join(out)


GLOBAL_FIXES = """
-- slug harus kebab-case huruf kecil (kontrak master Bagian 5)
update products set slug = lower(slug) where slug <> lower(slug);
-- string lights 5 m: dimensi nol di DB
update products set dimensions = '{"width_cm": 500, "depth_cm": 1, "height_cm": 1}'::jsonb
where slug = 'bina-string-lights';
-- deskripsi singkat untuk produk yang belum punya: kalimat pertama deskripsi
update products set short_description_i18n = jsonb_build_object(
    'en', split_part(description_i18n->>'en', '. ', 1) || case when description_i18n->>'en' like '%. %' then '.' else '' end,
    'id', split_part(description_i18n->>'id', '. ', 1) || case when description_i18n->>'id' like '%. %' then '.' else '' end)
where short_description_i18n = '{}'::jsonb and description_i18n ? 'en' and description_i18n ? 'id';
update products set
  meta_title_i18n = jsonb_build_object('en', (name_i18n->>'en') || ' | KRIYA', 'id', (name_i18n->>'id') || ' | KRIYA'),
  meta_description_i18n = short_description_i18n
where meta_title_i18n = '{}'::jsonb and name_i18n ? 'en' and name_i18n ? 'id';
-- terjemahan warna yang masih kosong untuk produk seed asli
update product_variants set color_i18n = jsonb_build_object('en', color, 'id', case color
    when 'grey' then 'abu-abu' when 'black' then 'hitam' when 'cream' then 'krem'
    when 'white' then 'putih' else color end)
where color is not null and (color_i18n is null or color_i18n = '{}'::jsonb);
"""


def psql(sql: str) -> None:
    load_dotenv()
    env = {**os.environ, "PGCLIENTENCODING": "UTF8"}
    proc = subprocess.run(
        ["psql", os.environ["SUPABASE_DB_URL"], "-v", "ON_ERROR_STOP=1", "-1", "-f", "-"],
        input=sql, text=True, encoding="utf-8", env=env, capture_output=True,
    )
    sys.stdout.write(proc.stdout[-2000:])
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit(proc.returncode)


def cmd_sql() -> None:
    body = "\n".join(spec_sql(s) for s in SPECS)
    psql(body + GLOBAL_FIXES)
    print("sql: selesai")


def fetch_json(url: str, headers: dict[str, str]) -> dict[str, object]:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        parsed: object = json.loads(resp.read())
    if not isinstance(parsed, dict):
        raise ValueError(f"unexpected response from {url}")
    return parsed


def cmd_images() -> None:
    load_dotenv()
    pexels_key = os.environ["PEXELS_API_KEY"]
    supa_url = os.environ["NEXT_PUBLIC_SUPABASE_URL"].rstrip("/")
    service_key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    used: set[int] = set()
    credits: list[str] = []
    rows: list[str] = []
    for spec in SPECS:
        resp = fetch_json(
            "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
                {"query": spec["query"], "per_page": 20, "orientation": "landscape"}),
            {"Authorization": pexels_key, "User-Agent": "kriya-catalog-fix"},
        )
        photos = resp.get("photos")
        if not isinstance(photos, list):
            print(f"  {spec['slug']}: tidak ada hasil")
            continue
        chosen = 0
        for photo in photos:
            if not isinstance(photo, dict) or chosen >= IMAGES_PER_PRODUCT:
                continue
            pid = photo.get("id")
            src = photo.get("src")
            if not isinstance(pid, int) or pid in used or not isinstance(src, dict):
                continue
            url = src.get("large")
            if not isinstance(url, str):
                continue
            chosen += 1
            used.add(pid)
            key = f"{spec['slug']}-{chosen}.jpg"
            img_req = urllib.request.Request(url, headers={"User-Agent": "kriya-catalog-fix"})
            with urllib.request.urlopen(img_req, timeout=60) as img:
                data = img.read()
            up = urllib.request.Request(
                f"{supa_url}/storage/v1/object/{BUCKET}/{key}", data=data, method="POST",
                headers={"Authorization": f"Bearer {service_key}", "Content-Type": "image/jpeg",
                         "x-upsert": "true"})
            urllib.request.urlopen(up, timeout=60).close()
            alt_en = f"{spec['name_en']} - view {chosen}"
            alt_id = f"{spec['name_id']} — tampilan {chosen}"
            rows.append(
                f"({q(spec['slug'])}, {q(BUCKET + '/' + key)}, {q(alt_en)}, "
                f"{qj({'en': alt_en, 'id': alt_id})}, {'true' if chosen == 1 else 'false'})")
            credits.append(f"- {key} — Pexels photo {pid} by {photo.get('photographer')} ({photo.get('url')})")
        print(f"  {spec['slug']}: {chosen} gambar")
    if not rows:
        return
    psql(f"""
delete from product_images where product_id in (select id from products where slug in (
  {', '.join(q(s['slug']) for s in SPECS)}));
insert into product_images (product_id, storage_path, alt, alt_i18n, is_primary)
select p.id, v.path, v.alt, v.alt_i18n, v.primary_
from (values {', '.join(rows)}) as v(slug, path, alt, alt_i18n, primary_)
join products p on p.slug = v.slug;""")
    with CREDITS_FILE.open("a", encoding="utf-8") as f:
        f.write("\n\n## Perbaikan katalog (34 produk)\n\n" + "\n".join(credits) + "\n")
    print("images: selesai")


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ("sql", "images"):
        sys.exit(__doc__)
    cmd_sql() if sys.argv[1] == "sql" else cmd_images()


if __name__ == "__main__":
    main()
