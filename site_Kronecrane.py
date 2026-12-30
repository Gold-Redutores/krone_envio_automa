import hashlib
import os
import re
import shutil
import subprocess
import time
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

try:
    from PIL import Image, ImageOps
    PILLOW_DISPONIVEL = True
except ImportError:
    PILLOW_DISPONIVEL = False


BASE_DIR = Path(__file__).resolve().parent

# =====================================================================
# CONFIGURAÇÃO DO PROJETO (EDITE AQUI PARA ADICIONAR UNIDADES OU BOTÕES)
# =====================================================================

TITULO_SITE = "MANUTENÇÕES KONECRANES"
LOGO_ESQUERDA = "assets/img/logo_gold.png"
LOGO_DIREITA = "assets/img/logo_konecranes.png"
FUNDO_HOME = "assets/img/fundo_hidreletrica.jpg"

# Se True, renomeia arquivos/subpastas de mídia com acentos/espaços estranhos
# para nomes seguros (slug) automaticamente antes de gerar os HTMLs.
RENOMEAR_ARQUIVOS_AUTOMATICAMENTE = True

# Se True, redimensiona/comprime fotos JPG/JPEG grandes automaticamente para uso web
# (mantendo cópia original em _backup_originais/, que fica fora do Git).
OTIMIZAR_FOTOS_AUTOMATICAMENTE = True
PASTA_BACKUP_ORIGINAIS = BASE_DIR / "_backup_originais"
LARGURA_MAX_FOTO = 1600
QUALIDADE_JPEG = 80
TAMANHO_MIN_OTIMIZACAO_KB = 400

UNIDADES = [
    {
        "id": "tijoa",
        "nome": "PONTE ROLANTE - TIJOA",
        "descricao": "Manutenção Preventiva e Revisão de Redutores",
        "pasta_midia": "midia/PONTE ROLANTE - TIJOA",
        "fundo": "assets/img/fundo_hidreletrica.jpg",
    },
    {
        "id": "furnas",
        "nome": "PONTE ROLANTE - FURNAS",
        "descricao": "Inspeção Estrutural e Revisão de Redutores",
        "pasta_midia": "midia/PONTE ROLANTE - FURNAS",
        "fundo": "assets/img/fundo_hidreletrica.jpg",
    },
    {
        "id": "mascarenha_de_moraes",
        "nome": "PONTE ROLANTE - MASCARENHA DE MORAES",
        "descricao": "Manutenção Preventiva e Revisão de Redutores",
        "pasta_midia": "midia/PONTE ROLANTE - MASCARENHA DE MORAES",
        "fundo": "assets/img/fundo_hidreletrica.jpg",
    },
    {
        "id": "manso",
        "nome": "PONTE ROLANTE - MANSO",
        "descricao": "Manutenção Preventiva e Revisão de Redutores",
        "pasta_midia": "midia/PONTE ROLANTE - MANSO",
        "fundo": "assets/img/fundo_hidreletrica.jpg",
    },
]

CATEGORIAS_FOTOS = [
    {"id": "desmontagem", "titulo": "Fotos Desmontagem", "icone": "🔧"},
    {"id": "dimensional", "titulo": "Dimensional", "icone": "📐"},
    {"id": "montagem", "titulo": "Fotos de Montagem", "icone": "⚙️"},
]

CATEGORIAS_LAUDOS = [
    {"id": "laudos-dimensionais", "pasta": "Laudos - Dimensionais", "titulo": "Laudos - Dimensionais", "icone": "📐"},
    {"id": "laudos-end", "pasta": "Laudos - END", "titulo": "Laudos - END", "icone": "🧪"},
    {"id": "laudos-analises-vibracao", "pasta": "Laudos - Análises de Vibração", "titulo": "Laudos - Análises de Vibração", "icone": "〽️"},
]

SUBPASTAS_END = [
    {"id": "liquidos-penetrantes", "pasta": "Liquidos Penetrantes", "titulo": "Liquidos Penetrantes", "icone": "💧"},
    {"id": "particulas-magneticas", "pasta": "Particulas Magnéticas", "titulo": "Particulas Magnéticas", "icone": "🧲"},
    {"id": "eddy-current", "pasta": "Eddy Current", "titulo": "Eddy Current", "icone": "⚡"},
]

PARTES_DIMENSIONAL = [
    {"id": "red_direcao_carro", "titulo": "RED DIRECAO CARRO"},
    {"id": "red_principal", "titulo": "RED PRINCIPAL"},
    {"id": "red_translacao_ponte", "titulo": "RED TRANSLACAO PONTE"},
]

DOCUMENTOS_OCULTOS = {"rd540.pdf", "rd435.pdf", "konecranes.pdf"}

# =====================================================================
# CONFIGURAÇÃO DO GITHUB (PREENCHA SUAS CREDENCIAIS / REPOSITÓRIO)
# =====================================================================

SINCRONIZAR_GITHUB = True
# Exemplo de URL sem credenciais: "https://github.com/SEU_USUARIO/SEU_REPO.git"
GITHUB_REPO_URL = os.getenv("GITHUB_REPO_URL", "").strip()
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main").strip()
# Opcional: usuário e Personal Access Token (PAT) para HTTPS
GITHUB_USERNAME = os.getenv("GITHUB_USERNAME", "").strip()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
# Nome e e-mail usados caso o Git local ainda não tenha user.name / user.email configurados
GIT_AUTHOR_NAME = os.getenv("GIT_AUTHOR_NAME", "Atualizador Site").strip()
GIT_AUTHOR_EMAIL = os.getenv("GIT_AUTHOR_EMAIL", "atualizador@example.com").strip()

# =====================================================================
# SANITIZAÇÃO / PADRONIZAÇÃO DE NOMES (SLUG)
# =====================================================================

def remover_acentos(texto: str) -> str:
    normalizado = unicodedata.normalize("NFKD", texto)
    return normalizado.encode("ascii", "ignore").decode("ascii")


def sanitizar_nome_arquivo(nome_arquivo: str) -> str:
    """
    Converte o nome de um arquivo para um padrão seguro (letras minúsculas,
    números, hifens e underscores, sem acentos, espaços extras ou hífen no final),
    preservando a extensão em minúsculas.
    """
    caminho = Path(nome_arquivo)
    extensao = caminho.suffix.lower()
    base = remover_acentos(caminho.stem).lower()
    base = re.sub(r"[^a-z0-9_-]+", "-", base)
    base = re.sub(r"-{2,}", "-", base)
    base = re.sub(r"_{2,}", "_", base)
    base = base.strip("-_")
    if not base:
        base = "arquivo"
    return f"{base}{extensao}"


def sanitizar_nome_pasta(nome_pasta: str) -> str:
    """
    Padroniza nomes de subpastas internas de mídia/laudos mantendo legibilidade
    e evitando caracteres especiais ou espaços duplicados.
    """
    base = remover_acentos(nome_pasta).lower()
    base = re.sub(r"[^a-z0-9_-]+", "-", base)
    base = re.sub(r"-{2,}", "-", base)
    base = re.sub(r"_{2,}", "_", base)
    return base.strip("-_") or "pasta"


def sanitizar_arquivos_na_pasta(pasta: Path, alertas: list[str]) -> None:
    """
    Renomeia arquivos dentro de `pasta` (não recursivo) para o padrão seguro
    quando `RENOMEAR_ARQUIVOS_AUTOMATICAMENTE` está ativo.
    """
    if not pasta.exists() or not pasta.is_dir():
        return

    for item in sorted(pasta.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file():
            continue
        if item.name.casefold() in ("thumbs.db", "desktop.ini"):
            continue
        novo_nome = sanitizar_nome_arquivo(item.name)
        if item.name == novo_nome:
            continue

        destino = item.with_name(novo_nome)
        if destino.exists() and destino.resolve() != item.resolve():
            # Evita sobrescrever outro arquivo existente com mesmo slug
            stem = destino.stem
            sufixo = destino.suffix
            contador = 1
            while destino.exists():
                destino = item.with_name(f"{stem}-{contador}{sufixo}")
                contador += 1

        if RENOMEAR_ARQUIVOS_AUTOMATICAMENTE:
            item.rename(destino)
            alertas.append(f"[RENOMEADO] '{item.name}' -> '{destino.name}' em '{pasta.relative_to(BASE_DIR)}'")
        else:
            alertas.append(f"[AVISO NOME] '{item.relative_to(BASE_DIR)}' fora do padrão (sugerido: '{novo_nome}')")


# =====================================================================
# VALIDAÇÃO DE ARQUIVOS E CODIFICAÇÃO DE URL
# =====================================================================

def otimizar_foto(caminho: Path, alertas: list[str]) -> tuple[int, int]:
    """
    Redimensiona e recomprime fotos JPG/JPEG grandes para carregamento e envio rápidos.
    Mantém backup do original em `_backup_originais/` na primeira otimização.
    Retorna (bytes_antes, bytes_depois).
    """
    if not OTIMIZAR_FOTOS_AUTOMATICAMENTE or not PILLOW_DISPONIVEL:
        return (0, 0)
    if caminho.suffix.lower() not in (".jpg", ".jpeg"):
        return (0, 0)

    try:
        tamanho_antes = caminho.stat().st_size
        with Image.open(caminho) as img:
            largura, altura = img.size
            if (
                tamanho_antes <= TAMANHO_MIN_OTIMIZACAO_KB * 1024
                and max(largura, altura) <= LARGURA_MAX_FOTO
            ):
                return (tamanho_antes, tamanho_antes)

            img_corrigida = ImageOps.exif_transpose(img)
            if img_corrigida.mode not in ("RGB", "L"):
                img_corrigida = img_corrigida.convert("RGB")
            if max(img_corrigida.size) > LARGURA_MAX_FOTO:
                img_corrigida.thumbnail((LARGURA_MAX_FOTO, LARGURA_MAX_FOTO), Image.Resampling.LANCZOS)

            temp_path = caminho.with_name(f".opt_tmp_{caminho.name}")
            img_corrigida.save(
                temp_path,
                format="JPEG",
                quality=QUALIDADE_JPEG,
                optimize=True,
                progressive=True,
            )

        tamanho_depois = temp_path.stat().st_size
        if tamanho_depois < tamanho_antes * 0.95 and (tamanho_antes - tamanho_depois) >= 20 * 1024:
            relativo = caminho.relative_to(BASE_DIR)
            destino_backup = PASTA_BACKUP_ORIGINAIS / relativo
            if not destino_backup.exists():
                destino_backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(caminho, destino_backup)
            temp_path.replace(caminho)
            return (tamanho_antes, tamanho_depois)

        temp_path.unlink(missing_ok=True)
        return (tamanho_antes, tamanho_antes)
    except Exception as exc:
        alertas.append(f"[AVISO OTIMIZACAO] Falha ao otimizar '{caminho.name}': {exc}")
        return (0, 0)


def escrever_se_mudou(caminho: Path, conteudo: str, encoding: str = "utf-8") -> bool:
    """
    Grava o arquivo apenas quando o conteúdo mudou, evitando diffs e commits desnecessários.
    """
    if caminho.exists():
        try:
            atual = caminho.read_text(encoding=encoding)
            if atual == conteudo:
                return False
        except OSError:
            pass
    caminho.write_text(conteudo, encoding=encoding)
    return True


def url_path(caminho: str) -> str:
    """
    Codifica um caminho relativo para uso em href/src, garantindo que
    a codificação ocorra UMA ÚNICA VEZ (evita %2520).
    """
    return quote(caminho.replace(os.sep, "/"), safe="/")


def validar_arquivo_existe(arquivo_real: Path, alertas: list[str]) -> bool:
    """
    Confirma se o arquivo existe, é um arquivo regular e está contido em BASE_DIR.
    """
    try:
        resolvido = arquivo_real.resolve()
        base_resolvido = BASE_DIR.resolve()
        if base_resolvido not in resolvido.parents and resolvido != base_resolvido:
            alertas.append(f"[BLOQUEADO] Caminho fora do diretório base: {arquivo_real}")
            return False
        if not resolvido.exists() or not resolvido.is_file():
            alertas.append(f"[404 EVITADO] Arquivo inexistente no disco: {arquivo_real}")
            return False
        return True
    except OSError as exc:
        alertas.append(f"[ERRO ARQUIVO] Falha ao validar '{arquivo_real}': {exc}")
        return False


def gerar_href_validado(
    arquivo_real: Path,
    caminho_relativo_web: str,
    alertas: list[str],
    versao: str | None = None,
) -> str | None:
    """
    Valida a existência física do arquivo antes de montar o link/src.
    Retorna None se o arquivo não existir, impedindo links quebrados (404).
    """
    if not validar_arquivo_existe(arquivo_real, alertas):
        return None
    codificado = url_path(caminho_relativo_web)
    if versao:
        return f"{codificado}?v={versao}"
    return codificado


# =====================================================================
# CSS E JS
# =====================================================================

CSS_CONTENT = """
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
    font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
}

body {
    min-height: 100vh;
    background-size: cover;
    background-position: center;
    background-attachment: fixed;
    color: #ffffff;
    display: flex;
    flex-direction: column;
}

.overlay {
    min-height: 100vh;
    background: rgba(10, 20, 35, 0.72);
    backdrop-filter: blur(3px);
    display: flex;
    flex-direction: column;
}

header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 15px 40px;
    background: rgba(0, 0, 0, 0.65);
    border-bottom: 2px solid #f59e0b;
    box-shadow: 0 4px 15px rgba(0,0,0,0.4);
}

header img.logo {
    height: 60px;
    max-width: 180px;
    object-fit: contain;
    background: rgba(255, 255, 255, 0.9);
    padding: 6px 12px;
    border-radius: 6px;
}

header h1 {
    font-size: 1.8rem;
    letter-spacing: 2px;
    text-align: center;
    color: #ffffff;
    text-transform: uppercase;
    font-weight: 700;
}

main {
    flex: 1;
    max-width: 1200px;
    width: 100%;
    margin: 0 auto;
    padding: 40px 20px;
}

.page-title {
    text-align: center;
    margin-bottom: 35px;
}

.page-title h2 {
    font-size: 2rem;
    margin-bottom: 8px;
    color: #f59e0b;
}

.page-title p {
    font-size: 1.1rem;
    color: #d1d5db;
}

.grid-botoes {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    gap: 25px;
    margin-top: 20px;
}

.card-btn {
    background: rgba(255, 255, 255, 0.1);
    border: 1px solid rgba(255, 255, 255, 0.25);
    border-radius: 12px;
    padding: 30px 25px;
    text-decoration: none;
    color: #ffffff;
    transition: all 0.3s ease;
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    backdrop-filter: blur(8px);
}

.card-btn:hover {
    transform: translateY(-6px);
    background: rgba(245, 158, 11, 0.25);
    border-color: #f59e0b;
    box-shadow: 0 10px 25px rgba(0, 0, 0, 0.5);
}

.card-btn .icon {
    font-size: 2.5rem;
    margin-bottom: 15px;
}

.card-btn h3 {
    font-size: 1.3rem;
    margin-bottom: 8px;
}

.card-btn span {
    font-size: 0.9rem;
    color: #d1d5db;
}

.btn-voltar {
    display: inline-block;
    margin-bottom: 25px;
    padding: 10px 20px;
    background: rgba(255, 255, 255, 0.15);
    color: #fff;
    text-decoration: none;
    border-radius: 6px;
    font-weight: 600;
    transition: 0.2s;
}

.btn-voltar:hover {
    background: #f59e0b;
    color: #000;
}

.google-photos-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    grid-auto-rows: 200px;
    gap: 8px;
    background: #ffffff;
    padding: 12px;
    border-radius: 12px;
}

.photo-item {
    position: relative;
    overflow: hidden;
    border-radius: 4px;
    cursor: pointer;
    background: #e5e7eb;
}

.photo-item img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    transition: transform 0.3s ease;
}

.photo-item:hover img {
    transform: scale(1.05);
}

.lightbox {
    display: none;
    position: fixed;
    z-index: 9999;
    inset: 0;
    background: rgba(0, 0, 0, 0.95);
    justify-content: center;
    align-items: center;
    flex-direction: column;
}

.lightbox.active {
    display: flex;
}

.lightbox img {
    max-width: 90%;
    max-height: 82vh;
    border-radius: 4px;
    box-shadow: 0 0 30px rgba(0,0,0,0.8);
}

.lightbox-caption {
    color: #e5e7eb;
    margin-top: 12px;
    font-size: 0.95rem;
}

.lightbox-close, .lightbox-prev, .lightbox-next {
    position: absolute;
    color: white;
    font-size: 2.2rem;
    cursor: pointer;
    background: rgba(255,255,255,0.1);
    border: none;
    border-radius: 50%;
    width: 48px;
    height: 48px;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: 0.2s;
}

.lightbox-close:hover, .lightbox-prev:hover, .lightbox-next:hover {
    background: rgba(255,255,255,0.3);
}

.lightbox-close { top: 20px; right: 30px; }
.lightbox-prev { left: 25px; top: 50%; transform: translateY(-50%); }
.lightbox-next { right: 25px; top: 50%; transform: translateY(-50%); }

.laudos-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.laudo-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: rgba(255, 255, 255, 0.12);
    padding: 18px 25px;
    border-radius: 8px;
    border-left: 4px solid #f59e0b;
}

.laudo-item a {
    background: #f59e0b;
    color: #000;
    padding: 8px 18px;
    border-radius: 6px;
    text-decoration: none;
    font-weight: bold;
}

.documentos-section {
    margin-bottom: 25px;
}

.documentos-section h3 {
    margin-bottom: 12px;
    color: #f59e0b;
}

.documentos-list {
    display: flex;
    flex-direction: column;
    gap: 10px;
}

.documento-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 20px;
    background: rgba(255, 255, 255, 0.12);
    padding: 14px 18px;
    border-radius: 8px;
    border-left: 4px solid #f59e0b;
}

.documento-item a {
    flex-shrink: 0;
    background: #f59e0b;
    color: #000;
    padding: 8px 18px;
    border-radius: 6px;
    text-decoration: none;
    font-weight: bold;
}

@media (max-width: 768px) {
    header {
        flex-direction: column;
        gap: 12px;
        padding: 15px;
    }
    header h1 {
        font-size: 1.3rem;
    }
    .documento-item,
    .laudo-item {
        align-items: flex-start;
        flex-direction: column;
    }
}
"""

JS_CONTENT = """
document.addEventListener("DOMContentLoaded", () => {
    const documentosOcultos = new Set(["rd540.pdf", "rd435.pdf", "konecranes.pdf"]);
    document.querySelectorAll(".documento-item, .laudo-item").forEach((item) => {
        const nome = item.querySelector("strong");
        if (nome && documentosOcultos.has(nome.textContent.trim().toLowerCase())) {
            item.remove();
        }
    });

    const photos = Array.from(document.querySelectorAll(".photo-item img"));
    if (photos.length === 0) return;

    const lightbox = document.createElement("div");
    lightbox.className = "lightbox";
    lightbox.innerHTML = `
        <button class="lightbox-close" title="Fechar">&times;</button>
        <button class="lightbox-prev" title="Anterior">&#10094;</button>
        <img src="" alt="Visualização">
        <div class="lightbox-caption"></div>
        <button class="lightbox-next" title="Próxima">&#10095;</button>
    `;
    document.body.appendChild(lightbox);

    const lbImg = lightbox.querySelector("img");
    const lbCaption = lightbox.querySelector(".lightbox-caption");
    let currentIndex = 0;

    function showPhoto(index) {
        if (index < 0) index = photos.length - 1;
        if (index >= photos.length) index = 0;
        currentIndex = index;
        lbImg.src = photos[currentIndex].src;
        lbCaption.textContent = `${photos[currentIndex].alt} (${currentIndex + 1} de ${photos.length})`;
        lightbox.classList.add("active");
    }

    photos.forEach((img, idx) => {
        img.parentElement.addEventListener("click", () => showPhoto(idx));
    });

    lightbox.querySelector(".lightbox-close").addEventListener("click", () => lightbox.classList.remove("active"));
    lightbox.querySelector(".lightbox-prev").addEventListener("click", () => showPhoto(currentIndex - 1));
    lightbox.querySelector(".lightbox-next").addEventListener("click", () => showPhoto(currentIndex + 1));

    document.addEventListener("keydown", (e) => {
        if (!lightbox.classList.contains("active")) return;
        if (e.key === "Escape") lightbox.classList.remove("active");
        if (e.key === "ArrowLeft") showPhoto(currentIndex - 1);
        if (e.key === "ArrowRight") showPhoto(currentIndex + 1);
    });
});
"""

CACHE_VERSION = hashlib.sha256((CSS_CONTENT + JS_CONTENT).encode("utf-8")).hexdigest()[:10]


# =====================================================================
# FUNÇÕES GERADORAS DE HTML
# =====================================================================

def gerar_cabecalho(nivel_pasta=""):
    return f"""
    <header>
        <img src="{nivel_pasta}{LOGO_ESQUERDA}" alt="Logo Gold Máquinas" class="logo">
        <h1>{TITULO_SITE}</h1>
        <img src="{nivel_pasta}{LOGO_DIREITA}" alt="Logo Konecranes" class="logo">
    </header>
    """


def template_base(titulo_aba, fundo_url, conteudo_main, nivel_pasta=""):
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <title>{titulo_aba} - {TITULO_SITE}</title>
    <link rel="stylesheet" href="{nivel_pasta}assets/css/style.css?v={CACHE_VERSION}">
</head>
<body style="background-image: url('{fundo_url}');">
    <div class="overlay">
        {gerar_cabecalho(nivel_pasta)}
        <main>
            {conteudo_main}
        </main>
    </div>
    <script src="{nivel_pasta}assets/js/gallery.js?v={CACHE_VERSION}"></script>
</body>
</html>
"""


def listar_arquivos(pasta: Path, extensoes: tuple[str, ...], alertas: list[str]) -> list[str]:
    pasta = Path(pasta)
    if not pasta.exists():
        pasta.mkdir(parents=True, exist_ok=True)
        return []

    sanitizar_arquivos_na_pasta(pasta, alertas)
    otimizar_nesta_pasta = any(ext in (".jpg", ".jpeg") for ext in extensoes)

    arquivos_validos = []
    for item in sorted(pasta.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file():
            continue
        if not item.name.lower().endswith(extensoes):
            continue
        if ".pdf" in extensoes and item.name.casefold() in DOCUMENTOS_OCULTOS:
            continue
        if otimizar_nesta_pasta and item.suffix.lower() in (".jpg", ".jpeg"):
            antes, depois = otimizar_foto(item, alertas)
            if antes > depois > 0:
                economia_mb = (antes - depois) / (1024 * 1024)
                alertas.append(
                    f"[OTIMIZADA] '{item.relative_to(BASE_DIR)}': "
                    f"{antes / (1024 * 1024):.2f} MB -> {depois / (1024 * 1024):.2f} MB "
                    f"(-{economia_mb:.2f} MB)"
                )
        if validar_arquivo_existe(item, alertas):
            arquivos_validos.append(item.name)
    return arquivos_validos


def localizar_pasta(pasta_raiz: Path, nome: str, alertas: list[str]) -> Path:
    pasta_raiz = Path(pasta_raiz)
    pasta_exata = pasta_raiz / nome
    if pasta_exata.exists() and pasta_exata.is_dir():
        return pasta_exata

    nome_normalizado = " ".join(nome.split()).casefold()
    slug_alvo = sanitizar_nome_pasta(nome)

    if pasta_raiz.exists():
        for pasta in pasta_raiz.iterdir():
            if not pasta.is_dir():
                continue
            nome_atual_norm = " ".join(pasta.name.split()).casefold()
            if nome_atual_norm == nome_normalizado or sanitizar_nome_pasta(pasta.name) == slug_alvo:
                return pasta

    pasta_exata.mkdir(parents=True, exist_ok=True)
    alertas.append(f"[CRIADA PASTA] '{pasta_exata.relative_to(BASE_DIR)}'")
    return pasta_exata


def montar_bloco_documentos(
    pdfs: list[str],
    pasta_fisica: Path,
    pasta_relativa_web: str,
    titulo_secao: str,
    alertas: list[str],
) -> str:
    if not pdfs:
        return ""
    itens_documentos = ""
    for pdf in pdfs:
        caminho_real = pasta_fisica / pdf
        href = gerar_href_validado(caminho_real, f"../{pasta_relativa_web}/{pdf}", alertas)
        if not href:
            continue
        itens_documentos += f"""
        <div class="documento-item">
            <span>📄 <strong>{escape(pdf)}</strong></span>
            <a href="{href}" target="_blank" rel="noopener noreferrer">Abrir / Baixar</a>
        </div>
        """
    if not itens_documentos:
        return ""
    return f"""
    <section class="documentos-section">
        <h3>{escape(titulo_secao)}</h3>
        <div class="documentos-list">{itens_documentos}</div>
    </section>
    """


def montar_bloco_galeria(
    fotos: list[str],
    pasta_fisica: Path,
    pasta_relativa_web: str,
    alertas: list[str],
) -> str:
    if not fotos:
        return f"""
        <div style="text-align:center; padding: 40px; background: rgba(0,0,0,0.4); border-radius: 10px;">
            <p>Nenhuma foto adicionada ainda na pasta <code>{escape(pasta_relativa_web)}/</code>.</p>
        </div>
        """

    itens_galeria = ""
    for foto in fotos:
        caminho_real = pasta_fisica / foto
        src = gerar_href_validado(caminho_real, f"../{pasta_relativa_web}/{foto}", alertas)
        if not src:
            continue
        itens_galeria += f"""
        <div class="photo-item">
            <img src="{src}" alt="{escape(foto)}" loading="lazy">
        </div>
        """

    if not itens_galeria:
        return f"""
        <div style="text-align:center; padding: 40px; background: rgba(0,0,0,0.4); border-radius: 10px;">
            <p>Nenhuma foto válida encontrada na pasta <code>{escape(pasta_relativa_web)}/</code>.</p>
        </div>
        """

    return f'<div class="google-photos-grid">{itens_galeria}</div>'


def montar_bloco_laudos(
    arquivos_laudo: list[str],
    pasta_fisica: Path,
    pasta_relativa_web: str,
    alertas: list[str],
) -> str:
    if not arquivos_laudo:
        return f"""
        <div style="text-align:center; padding: 40px; background: rgba(0,0,0,0.4); border-radius: 10px;">
            <p>Nenhum documento adicionado ainda na pasta <code>{escape(pasta_relativa_web)}/</code>.</p>
        </div>
        """

    itens = ""
    for nome_doc in arquivos_laudo:
        doc = pasta_fisica / nome_doc
        if not validar_arquivo_existe(doc, alertas):
            continue
        versao = str(doc.stat().st_mtime_ns)
        href = gerar_href_validado(doc, f"../{pasta_relativa_web}/{nome_doc}", alertas, versao=versao)
        if not href:
            continue
        itens += f"""
        <div class="laudo-item">
            <span>📄 <strong>{escape(nome_doc)}</strong></span>
            <a href="{href}" target="_blank" rel="noopener noreferrer">Abrir / Baixar</a>
        </div>
        """

    if not itens:
        return f"""
        <div style="text-align:center; padding: 40px; background: rgba(0,0,0,0.4); border-radius: 10px;">
            <p>Nenhum documento válido encontrado na pasta <code>{escape(pasta_relativa_web)}/</code>.</p>
        </div>
        """

    return f'<div class="laudos-list">{itens}</div>'


# =====================================================================
# GERAÇÃO DO SITE
# =====================================================================

def construir_site() -> list[str]:
    alertas: list[str] = []
    pasta_assets = BASE_DIR / "assets"
    pasta_unidades = BASE_DIR / "unidades"
    (pasta_assets / "css").mkdir(parents=True, exist_ok=True)
    (pasta_assets / "js").mkdir(parents=True, exist_ok=True)
    (pasta_assets / "img").mkdir(parents=True, exist_ok=True)
    pasta_unidades.mkdir(parents=True, exist_ok=True)

    # Garante que o GitHub Pages não processe com Jekyll
    escrever_se_mudou(BASE_DIR / ".nojekyll", "", encoding="utf-8")

    # Valida imagens principais
    for img_rel in (LOGO_ESQUERDA, LOGO_DIREITA, FUNDO_HOME):
        validar_arquivo_existe(BASE_DIR / img_rel, alertas)

    escrever_se_mudou(pasta_assets / "css" / "style.css", CSS_CONTENT.strip(), encoding="utf-8")
    escrever_se_mudou(pasta_assets / "js" / "gallery.js", JS_CONTENT.strip(), encoding="utf-8")

    # index.html
    botoes_unidades_html = ""
    for u in UNIDADES:
        botoes_unidades_html += f"""
        <a href="unidades/{u['id']}.html" class="card-btn">
            <div class="icon">🏗️</div>
            <h3>{escape(u['nome'])}</h3>
            <span>{escape(u['descricao'])}</span>
        </a>
        """

    conteudo_home = f"""
    <div class="page-title">
        <h2>Unidades em Manutenção</h2>
        <p>Selecione um equipamento abaixo para acessar registros fotográficos, dimensionais e laudos.</p>
    </div>
    <div class="grid-botoes">
        {botoes_unidades_html}
    </div>
    """

    escrever_se_mudou(
        BASE_DIR / "index.html",
        template_base("Início", FUNDO_HOME, conteudo_home, nivel_pasta=""),
        encoding="utf-8",
    )

    for u in UNIDADES:
        uid = u["id"]
        pasta_unidade_relativa = u["pasta_midia"].replace("/", os.sep).replace("\\", os.sep)
        pasta_unidade = BASE_DIR / pasta_unidade_relativa
        pasta_unidade_web = pasta_unidade_relativa.replace(os.sep, "/")
        pasta_unidade.mkdir(parents=True, exist_ok=True)

        for cat in CATEGORIAS_FOTOS:
            (pasta_unidade / cat["id"]).mkdir(parents=True, exist_ok=True)
            if cat["id"] == "dimensional":
                for parte in PARTES_DIMENSIONAL:
                    (pasta_unidade / cat["id"] / parte["id"]).mkdir(parents=True, exist_ok=True)

        pasta_laudos = pasta_unidade / "laudos"
        pasta_laudos.mkdir(parents=True, exist_ok=True)
        for categoria_laudo in CATEGORIAS_LAUDOS:
            pasta_categoria = localizar_pasta(pasta_laudos, categoria_laudo["pasta"], alertas)
            pasta_categoria.mkdir(parents=True, exist_ok=True)
            if categoria_laudo["id"] == "laudos-end":
                for subpasta_end in SUBPASTAS_END:
                    pasta_subend = localizar_pasta(pasta_categoria, subpasta_end["pasta"], alertas)
                    pasta_subend.mkdir(parents=True, exist_ok=True)

        caminho_fundo_unidade = f"../{u['fundo']}"

        botoes_internos = ""
        for cat in CATEGORIAS_FOTOS:
            descricao_categoria = (
                "Abrir pastas do dimensional"
                if cat["id"] == "dimensional"
                else "Abrir galeria de fotos"
            )
            botoes_internos += f"""
            <a href="{uid}_{cat['id']}.html" class="card-btn">
                <div class="icon">{cat['icone']}</div>
                <h3>{escape(cat['titulo'])}</h3>
                <span>{escape(descricao_categoria)}</span>
            </a>
            """

        botoes_internos += f"""
        <a href="{uid}_laudos.html" class="card-btn">
            <div class="icon">📄</div>
            <h3>Laudos Técnicos</h3>
            <span>Visualizar e baixar documentos</span>
        </a>
        """

        conteudo_unidade = f"""
        <a href="../index.html" class="btn-voltar">← Voltar para Unidades</a>
        <div class="page-title">
            <h2>{escape(u['nome'])}</h2>
            <p>{escape(u['descricao'])}</p>
        </div>
        <div class="grid-botoes">
            {botoes_internos}
        </div>
        """

        escrever_se_mudou(
            pasta_unidades / f"{uid}.html",
            template_base(u["nome"], caminho_fundo_unidade, conteudo_unidade, nivel_pasta="../"),
            encoding="utf-8",
        )

        # Galerias
        for cat in CATEGORIAS_FOTOS:
            if cat["id"] == "dimensional":
                botoes_partes = ""
                for parte in PARTES_DIMENSIONAL:
                    botoes_partes += f"""
                    <a href="{uid}_{cat['id']}_{parte['id']}.html" class="card-btn">
                        <div class="icon">📁</div>
                        <h3>{escape(parte['titulo'])}</h3>
                        <span>Abrir fotos</span>
                    </a>
                    """

                conteudo_dimensional = f"""
                <a href="{uid}.html" class="btn-voltar">← Voltar para {escape(u['nome'])}</a>
                <div class="page-title">
                    <h2>Dimensional</h2>
                    <p>{escape(u['nome'])}</p>
                </div>
                <div class="grid-botoes">
                    {botoes_partes}
                </div>
                """

                escrever_se_mudou(
                    pasta_unidades / f"{uid}_{cat['id']}.html",
                    template_base(
                        f"Dimensional - {u['nome']}",
                        caminho_fundo_unidade,
                        conteudo_dimensional,
                        nivel_pasta="../",
                    ),
                    encoding="utf-8",
                )

                for parte in PARTES_DIMENSIONAL:
                    pasta_fotos = pasta_unidade / cat["id"] / parte["id"]
                    pasta_fotos_relativa = f"{pasta_unidade_web}/{cat['id']}/{parte['id']}"
                    fotos = listar_arquivos(pasta_fotos, (".jpg", ".jpeg", ".png", ".webp"), alertas)
                    pdfs = listar_arquivos(pasta_fotos, (".pdf",), alertas)

                    bloco_documentos = montar_bloco_documentos(
                        pdfs,
                        pasta_fotos,
                        pasta_fotos_relativa,
                        "Documentos dimensionais",
                        alertas,
                    )
                    bloco_galeria = montar_bloco_galeria(
                        fotos,
                        pasta_fotos,
                        pasta_fotos_relativa,
                        alertas,
                    )

                    conteudo_galeria = f"""
                    <a href="{uid}_{cat['id']}.html" class="btn-voltar">← Voltar para Dimensional</a>
                    <div class="page-title">
                        <h2>{escape(parte['titulo'])}</h2>
                        <p>{escape(u['nome'])}</p>
                    </div>
                    {bloco_documentos}
                    {bloco_galeria}
                    """

                    escrever_se_mudou(
                        pasta_unidades / f"{uid}_{cat['id']}_{parte['id']}.html",
                        template_base(
                            f"{parte['titulo']} - {u['nome']}",
                            caminho_fundo_unidade,
                            conteudo_galeria,
                            nivel_pasta="../",
                        ),
                        encoding="utf-8",
                    )
                continue

            pasta_fotos = pasta_unidade / cat["id"]
            pasta_fotos_relativa = f"{pasta_unidade_web}/{cat['id']}"
            fotos = listar_arquivos(pasta_fotos, (".jpg", ".jpeg", ".png", ".webp"), alertas)
            pdfs = listar_arquivos(pasta_fotos, (".pdf",), alertas)

            bloco_documentos = montar_bloco_documentos(
                pdfs,
                pasta_fotos,
                pasta_fotos_relativa,
                "Documentos",
                alertas,
            )
            bloco_galeria = montar_bloco_galeria(
                fotos,
                pasta_fotos,
                pasta_fotos_relativa,
                alertas,
            )

            conteudo_galeria = f"""
            <a href="{uid}.html" class="btn-voltar">← Voltar para {escape(u['nome'])}</a>
            <div class="page-title">
                <h2>{escape(cat['titulo'])}</h2>
                <p>{escape(u['nome'])}</p>
            </div>
            {bloco_documentos}
            {bloco_galeria}
            """

            escrever_se_mudou(
                pasta_unidades / f"{uid}_{cat['id']}.html",
                template_base(
                    f"{cat['titulo']} - {u['nome']}",
                    caminho_fundo_unidade,
                    conteudo_galeria,
                    nivel_pasta="../",
                ),
                encoding="utf-8",
            )

        # Laudos
        botoes_laudos = ""
        for categoria_laudo in CATEGORIAS_LAUDOS:
            botoes_laudos += f"""
            <a href="{uid}_{categoria_laudo['id']}.html" class="card-btn">
                <div class="icon">{categoria_laudo['icone']}</div>
                <h3>{escape(categoria_laudo['titulo'])}</h3>
                <span>Abrir documentos</span>
            </a>
            """

        conteudo_laudos = f"""
        <a href="{uid}.html" class="btn-voltar">← Voltar para {escape(u['nome'])}</a>
        <div class="page-title">
            <h2>Laudos Técnicos</h2>
            <p>{escape(u['nome'])}</p>
        </div>
        <div class="grid-botoes">
            {botoes_laudos}
        </div>
        """

        escrever_se_mudou(
            pasta_unidades / f"{uid}_laudos.html",
            template_base(f"Laudos - {u['nome']}", caminho_fundo_unidade, conteudo_laudos, nivel_pasta="../"),
            encoding="utf-8",
        )

        for categoria_laudo in CATEGORIAS_LAUDOS:
            pasta_categoria = localizar_pasta(pasta_laudos, categoria_laudo["pasta"], alertas)
            pasta_categoria_relativa = f"{pasta_unidade_web}/laudos/{pasta_categoria.name}"

            if categoria_laudo["id"] == "laudos-end":
                botoes_end = ""
                for subpasta_end in SUBPASTAS_END:
                    botoes_end += f"""
                    <a href="{uid}_{subpasta_end['id']}.html" class="card-btn">
                        <div class="icon">{subpasta_end['icone']}</div>
                        <h3>{escape(subpasta_end['titulo'])}</h3>
                        <span>Abrir documentos</span>
                    </a>
                    """

                conteudo_end = f"""
                <a href="{uid}_laudos.html" class="btn-voltar">← Voltar para Laudos Técnicos</a>
                <div class="page-title">
                    <h2>Laudos - END</h2>
                    <p>{escape(u['nome'])}</p>
                </div>
                <div class="grid-botoes">
                    {botoes_end}
                </div>
                """

                escrever_se_mudou(
                    pasta_unidades / f"{uid}_laudos-end.html",
                    template_base(
                        f"Laudos - END - {u['nome']}",
                        caminho_fundo_unidade,
                        conteudo_end,
                        nivel_pasta="../",
                    ),
                    encoding="utf-8",
                )

                for subpasta_end in SUBPASTAS_END:
                    pasta_subend = localizar_pasta(pasta_categoria, subpasta_end["pasta"], alertas)
                    pasta_subend_relativa = (
                        f"{pasta_unidade_web}/laudos/"
                        f"{pasta_categoria.name}/"
                        f"{pasta_subend.name}"
                    )
                    laudos_end = listar_arquivos(
                        pasta_subend,
                        (".pdf", ".doc", ".docx", ".xlsx"),
                        alertas,
                    )
                    bloco_end = montar_bloco_laudos(
                        laudos_end,
                        pasta_subend,
                        pasta_subend_relativa,
                        alertas,
                    )

                    conteudo_subend = f"""
                    <a href="{uid}_laudos-end.html" class="btn-voltar">← Voltar para Laudos - END</a>
                    <div class="page-title">
                        <h2>{escape(subpasta_end['titulo'])}</h2>
                        <p>{escape(u['nome'])}</p>
                    </div>
                    {bloco_end}
                    """

                    escrever_se_mudou(
                        pasta_unidades / f"{uid}_{subpasta_end['id']}.html",
                        template_base(
                            f"{subpasta_end['titulo']} - {u['nome']}",
                            caminho_fundo_unidade,
                            conteudo_subend,
                            nivel_pasta="../",
                        ),
                        encoding="utf-8",
                    )
                continue

            laudos = listar_arquivos(
                pasta_categoria,
                (".pdf", ".doc", ".docx", ".xlsx"),
                alertas,
            )
            bloco_laudos = montar_bloco_laudos(
                laudos,
                pasta_categoria,
                pasta_categoria_relativa,
                alertas,
            )

            conteudo_categoria = f"""
            <a href="{uid}_laudos.html" class="btn-voltar">← Voltar para Laudos Técnicos</a>
            <div class="page-title">
                <h2>{escape(categoria_laudo['titulo'])}</h2>
                <p>{escape(u['nome'])}</p>
            </div>
            {bloco_laudos}
            """

            escrever_se_mudou(
                pasta_unidades / f"{uid}_{categoria_laudo['id']}.html",
                template_base(
                    f"{categoria_laudo['titulo']} - {u['nome']}",
                    caminho_fundo_unidade,
                    conteudo_categoria,
                    nivel_pasta="../",
                ),
                encoding="utf-8",
            )

    print("Site gerado com sucesso!")
    if alertas:
        print("\n--- RELATÓRIO DE NOMES E VALIDAÇÃO ---")
        for msg in alertas:
            print(msg)
    return alertas


# =====================================================================
# INTEGRAÇÃO COM GIT / GITHUB
# =====================================================================

def rodar_git(
    args: list[str],
    mascarar: str | None = None,
    stream: bool = False,
) -> subprocess.CompletedProcess:
    resultado = subprocess.run(
        ["git", *args],
        cwd=BASE_DIR,
        capture_output=not stream,
        text=True,
    )
    if resultado.returncode != 0:
        err = "" if stream else (resultado.stderr or resultado.stdout or "").strip()
        if mascarar and err:
            err = err.replace(mascarar, "***")
        detalhe = f": {err}" if err else ""
        raise RuntimeError(f"Falha no comando 'git {' '.join(args)}'{detalhe}")
    return resultado


def configurar_git_rapido() -> None:
    """
    Evita que o Git desperdice CPU tentando recomprimir arquivos já comprimidos
    (.jpg, .pdf) e melhora a estabilidade do envio HTTP.
    """
    configs = {
        "core.compression": "0",
        "core.looseCompression": "0",
        "pack.compression": "0",
        "core.bigFileThreshold": "5m",
        "http.postBuffer": "157286400",
    }
    for chave, valor in configs.items():
        subprocess.run(
            ["git", "config", chave, valor],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
        )


def montar_url_autenticada(repo_url: str, usuario: str, token: str) -> str:
    if not token:
        return repo_url
    if not repo_url.startswith("https://"):
        return repo_url
    sem_protocolo = repo_url[len("https://"):]
    if "@" in sem_protocolo:
        sem_protocolo = sem_protocolo.split("@", 1)[1]
    user_encoded = quote(usuario or "token", safe="")
    token_encoded = quote(token, safe="")
    return f"https://{user_encoded}:{token_encoded}@{sem_protocolo}"


def salvar_no_github() -> None:
    if not SINCRONIZAR_GITHUB:
        print("Sincronização com o GitHub desativada (SINCRONIZAR_GITHUB = False).")
        return

    print("\n--- SINCRONIZANDO COM O GITHUB ---")
    index_lock = BASE_DIR / ".git" / "index.lock"
    if index_lock.exists():
        raise RuntimeError(
            "Arquivo '.git/index.lock' encontrado (outro comando Git pode estar em execução). "
            "Aguarde terminar ou remova o lock antes de tentar novamente."
        )

    if not (BASE_DIR / ".git").exists():
        rodar_git(["init"])
        rodar_git(["branch", "-M", GITHUB_BRANCH])

    configurar_git_rapido()

    # Garante identidade local se ainda não estiver definida
    nome_cfg = subprocess.run(
        ["git", "config", "user.name"], cwd=BASE_DIR, capture_output=True, text=True
    ).stdout.strip()
    email_cfg = subprocess.run(
        ["git", "config", "user.email"], cwd=BASE_DIR, capture_output=True, text=True
    ).stdout.strip()

    if not nome_cfg:
        rodar_git(["config", "user.name", GIT_AUTHOR_NAME])
    if not email_cfg:
        rodar_git(["config", "user.email", GIT_AUTHOR_EMAIL])

    if GITHUB_REPO_URL:
        url_remote = montar_url_autenticada(GITHUB_REPO_URL, GITHUB_USERNAME, GITHUB_TOKEN)
        remotes = subprocess.run(
            ["git", "remote"], cwd=BASE_DIR, capture_output=True, text=True
        ).stdout.split()
        if "origin" in remotes:
            rodar_git(["remote", "set-url", "origin", url_remote], mascarar=GITHUB_TOKEN)
        else:
            rodar_git(["remote", "add", "origin", url_remote], mascarar=GITHUB_TOKEN)

    t0 = time.time()
    print("[1/3] Adicionando arquivos modificados (vídeos e TIJUA/ ignorados pelo .gitignore)...", flush=True)
    rodar_git(["add", "-A"], stream=True)
    print(f"      Concluído em {time.time() - t0:.1f}s.", flush=True)

    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=BASE_DIR, capture_output=True, text=True
    ).stdout.strip()

    if not status:
        print("Nenhuma alteração nova para enviar ao GitHub.", flush=True)
        return

    qtd_linhas = len(status.splitlines())
    t1 = time.time()
    print(f"[2/3] Criando commit com {qtd_linhas} item(ns)...", flush=True)
    mensagem_commit = f"Atualiza site e arquivos de manutencao ({time.strftime('%Y-%m-%d %H:%M:%S')})"
    rodar_git(["commit", "-m", mensagem_commit])
    print(f"      Concluído em {time.time() - t1:.1f}s.", flush=True)

    try:
        t2 = time.time()
        print(f"[3/3] Enviando para o GitHub (branch '{GITHUB_BRANCH}')...", flush=True)
        rodar_git(["push", "--progress", "-u", "origin", GITHUB_BRANCH], mascarar=GITHUB_TOKEN, stream=True)
        print(f"Enviado com sucesso em {time.time() - t2:.1f}s!", flush=True)
    finally:
        # Remove token da URL remota salva no .git/config após o push, mantendo apenas a URL limpa
        if GITHUB_REPO_URL and GITHUB_TOKEN:
            subprocess.run(
                ["git", "remote", "set-url", "origin", GITHUB_REPO_URL],
                cwd=BASE_DIR,
                capture_output=True,
                text=True,
            )


if __name__ == "__main__":
    construir_site()
    try:
        salvar_no_github()
    except RuntimeError as erro:
        print(f"[ERRO GITHUB] {erro}")
