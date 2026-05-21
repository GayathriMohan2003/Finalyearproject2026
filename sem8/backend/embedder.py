from sentence_transformers import SentenceTransformer

# Load the model only once
model = SentenceTransformer("all-mpnet-base-v2")

def embed(text_list):
    """
    Converts text into numerical vectors
    """
    return model.encode(
        text_list,
        convert_to_numpy=True,
        show_progress_bar=True
    )
