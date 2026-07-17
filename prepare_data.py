import pandas as pd
import os

def prepare_import_files():
    # 1. Define file paths
    input_file = 'data/import/etymology.csv.gz'
    nodes_file = 'data/import/nodes.csv'
    edges_file = 'data/import/edges.csv'

    print(f"Loading compressed CSV: {input_file} (This may take a minute...)")
    
    # Read the CSV. We use low_memory=False because the file is massive
    df = pd.read_csv(input_file, compression='gzip', low_memory=False)

    print("Extracting Node data...")
    
    # Get all "left side" (origin) words
    nodes_left = df[['term_id', 'lang', 'term']].copy()
    nodes_left.columns = [':ID', 'language', 'text']

    # Get all "right side" (related) words
    nodes_right = df[['related_term_id', 'related_lang', 'related_term']].copy()
    nodes_right.columns = [':ID', 'language', 'text']

    # Combine them into one big list
    all_nodes = pd.concat([nodes_left, nodes_right])
    
    # Clean the nodes: Drop rows where the ID is missing, then remove duplicates
    all_nodes = all_nodes.dropna(subset=[':ID'])
    all_nodes = all_nodes.drop_duplicates(subset=[':ID'])
    
    # Add the Neo4j label so the database knows these are "Word" nodes
    all_nodes[':LABEL'] = 'Word'

    # Save the nodes to disk
    print(f"Saving {len(all_nodes):,} unique nodes to {nodes_file}...")
    all_nodes.to_csv(nodes_file, index=False)

    print("Extracting Relationship data...")
    
    # Extract the connections
    edges = df[['term_id', 'related_term_id', 'reltype']].copy()
    edges.columns = [':START_ID', ':END_ID', ':TYPE']

    # Clean the edges: Drop any rows where either the start or end ID is missing
    edges = edges.dropna(subset=[':START_ID', ':END_ID'])

    # Save the edges to disk
    print(f"Saving {len(edges):,} relationships to {edges_file}...")
    edges.to_csv(edges_file, index=False)

    print("\nSuccess! Your data is ready for the neo4j-admin bulk importer.")
    print("You can now run the Docker import command.")

if __name__ == "__main__":
    # Ensure the import directory exists just in case
    os.makedirs('data/import', exist_ok=True)
    prepare_import_files()