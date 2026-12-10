"""Offline unit tests verifying upgraded pypdf, lxml, and LangChain 1.x integration."""

from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda
from pypdf import PdfReader

from src.rbi_nbfc_chatbot.chains.rag_chain import RAGChain
from src.rbi_nbfc_chatbot.config import PDF_PATH
from src.rbi_nbfc_chatbot.utils.document_loader import split_documents


def test_pypdf_reads_bundled_pdf() -> None:
    assert Path(PDF_PATH).exists()
    reader = PdfReader(str(PDF_PATH))
    assert len(reader.pages) > 0
    first_page_text = reader.pages[0].extract_text() or ""
    assert len(first_page_text) > 0


def test_lxml_parses_html() -> None:
    soup = BeautifulSoup("<html><body><p>RBI NBFC FAQ</p></body></html>", "lxml")
    assert soup.p is not None
    assert soup.p.get_text() == "RBI NBFC FAQ"


def test_split_documents_langchain_text_splitters() -> None:
    docs = [Document(page_content="NBFC regulation " * 100, metadata={"page": 1, "source": "test.pdf"})]
    chunks = split_documents(docs, chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1
    assert all(isinstance(c, Document) for c in chunks)


def test_rag_chain_lcel_offline() -> None:
    fake_docs = [Document(page_content="Minimum NOF is Rs. 10 crore.", metadata={"page": 5, "source": "rbi.pdf"})]
    fake_retriever = RunnableLambda(lambda _q: fake_docs)
    fake_llm = RunnableLambda(lambda prompt_value: f"Grounded: {str(prompt_value)[:30]}")

    with (
        patch("src.rbi_nbfc_chatbot.chains.rag_chain.ChatGoogleGenerativeAI", return_value=fake_llm),
        patch("src.rbi_nbfc_chatbot.chains.rag_chain.create_retriever", return_value=fake_retriever),
    ):
        chain = RAGChain(api_key="test-dummy-key-1234567890")
        result = chain.ask_question("What is the minimum NOF?", return_sources=True)
        assert result["question"] == "What is the minimum NOF?"
        assert result["answer"].startswith("Grounded:")
        assert len(result["sources"]) == 1
        assert result["sources"][0]["page"] == 5
        assert chain.ask("What is the minimum NOF?").startswith("Grounded:")
