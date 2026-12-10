"""RAG Chain implementation for RBI NBFC Chatbot.

This module provides the complete Retrieval-Augmented Generation pipeline
for answering questions about RBI NBFC regulations.
"""

from typing import Any, Dict, Optional

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import SecretStr

from ..config import GEMINI_MODEL, GOOGLE_API_KEY, RETRIEVAL_K, TEMPERATURE
from .retriever import create_retriever

# Default prompt template for RBI NBFC questions
DEFAULT_PROMPT_TEMPLATE = (
    "You are an expert assistant for RBI (Reserve Bank of India) NBFC "
    "(Non-Banking Financial Company) regulations.\n\n"
    "Use the following context from the RBI Master Direction to answer the question. "
    "If you cannot find the answer in the context, clearly state that the information "
    "is not available.\n\n"
    "IMPORTANT GUIDELINES:\n"
    "1. Answer ONLY based on the provided context\n"
    "2. Include specific section/paragraph references when available\n"
    "3. Be precise and cite regulatory requirements accurately\n"
    "4. Use clear, professional language\n"
    "5. If information is not in the context, say so clearly\n\n"
    "Context:\n{context}\n\n"
    "Question: {question}\n\n"
    "Answer:"
)


class RAGChain:
    """Retrieval-Augmented Generation chain for RBI NBFC chatbot.

    This class wraps the LangChain RAG pipeline and provides a clean interface
    for asking questions about RBI regulations.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        temperature: Optional[float] = None,
        k: Optional[int] = None,
        api_key: Optional[str] = None,
        prompt_template: Optional[str] = None,
    ):
        """Initialize the RAG chain.

        Args:
            model_name: Gemini model name (default: from config)
            temperature: Model temperature (default: from config)
            k: Number of documents to retrieve (default: from config)
            api_key: Google API key (default: from config)
            prompt_template: Custom prompt template (default: built-in)
        """
        self.model_name = model_name or GEMINI_MODEL
        self.temperature = temperature if temperature is not None else TEMPERATURE
        self.k = k or RETRIEVAL_K

        # Google Gemini
        self.api_key = api_key or GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("Google API key is required. Set GOOGLE_API_KEY in .env file")
        self.llm = ChatGoogleGenerativeAI(
            model=self.model_name,
            api_key=SecretStr(self.api_key),
            temperature=self.temperature,
        )

        # Create retriever
        self.retriever = create_retriever(k=self.k, api_key=self.api_key)

        # Create prompt
        template = prompt_template or DEFAULT_PROMPT_TEMPLATE
        self.prompt = PromptTemplate(
            template=template,
            input_variables=["context", "question"],
        )

        # Create LCEL QA chain
        self.qa_chain = self.prompt | self.llm | StrOutputParser()

    def ask_question(self, question: str, return_sources: bool = True) -> Dict[str, Any]:
        """Ask a question about RBI NBFC regulations.

        Args:
            question: The question to ask
            return_sources: Whether to include source documents in response

        Returns:
            Dictionary containing:
                - answer: The generated answer
                - sources: List of source documents (if return_sources=True)
                - model: Model name used
                - question: The original question
        """
        source_docs = self.retriever.invoke(question)
        context = "\n\n".join(doc.page_content for doc in source_docs)
        answer = self.qa_chain.invoke({"context": context, "question": question})

        response: Dict[str, Any] = {
            "question": question,
            "answer": answer,
            "model": self.model_name,
        }

        if return_sources:
            response["sources"] = [
                {
                    "content": doc.page_content,
                    "page": doc.metadata.get("page", "Unknown"),
                    "source": doc.metadata.get("source", "Unknown"),
                }
                for doc in source_docs
            ]

        return response

    def ask(self, question: str) -> str:
        """Ask a question and return just the answer text.

        Args:
            question: The question to ask

        Returns:
            The answer as a string
        """
        response = self.ask_question(question, return_sources=False)
        return str(response["answer"])


def build_rag_chain(
    model_name: Optional[str] = None,
    temperature: Optional[float] = None,
    k: Optional[int] = None,
    api_key: Optional[str] = None,
    prompt_template: Optional[str] = None,
) -> RAGChain:
    """Build and return a RAG chain instance.

    This is a convenience function for creating a RAG chain with default
    or custom configuration.

    Args:
        model_name: Gemini model name (default: from config)
        temperature: Model temperature (default: from config)
        k: Number of documents to retrieve (default: from config)
        api_key: Google API key (default: from config)
        prompt_template: Custom prompt template (default: built-in)

    Returns:
        RAGChain: Configured RAG chain instance
    """
    return RAGChain(
        model_name=model_name,
        temperature=temperature,
        k=k,
        api_key=api_key,
        prompt_template=prompt_template,
    )
