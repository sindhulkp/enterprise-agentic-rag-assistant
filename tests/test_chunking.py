from rag.chunking import chunk_pages, split_text


def test_split_short_text_single_chunk():
    assert split_text("Hello world.") == ["Hello world."]


def test_split_long_text_overlaps_and_covers():
    text = ("Annual leave policy details. " * 80).strip()
    chunks = split_text(text, chunk_size=300, overlap=60)
    assert len(chunks) > 3
    assert all(len(c) <= 300 for c in chunks)
    # Overlap: the start of a later chunk appears inside the previous one.
    assert chunks[1][:40] in chunks[0]


def test_chunk_metadata_preserves_file_page_and_ids():
    docs = chunk_pages([(1, "Page one text."), (2, "Page two text.")], "policy.pdf")
    assert [d.metadata["page"] for d in docs] == [1, 2]
    assert all(d.metadata["filename"] == "policy.pdf" for d in docs)
    ids = [d.metadata["chunk_id"] for d in docs]
    assert len(set(ids)) == len(ids)
    assert all("policy.pdf#p" in i for i in ids)


def test_empty_page_produces_no_chunks():
    assert chunk_pages([(1, "   ")], "empty.pdf") == []
