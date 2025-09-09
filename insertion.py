import pandas as pd
from neo4j import GraphDatabase
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_neo4j import GraphCypherQAChain, Neo4jGraph
# ========== CONFIG ==========
EXCEL_FILE = r"C:\Users\vemak\Downloads\INTEL_SKU.xlsx"  # change to your file
NEO4J_URI = "neo4j://127.0.0.1:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "12345678"
# ============================
graph = Neo4jGraph(url="neo4j://127.0.0.1:7687", username="neo4j", password="12345678")
chain = GraphCypherQAChain.from_llm(
    ChatGoogleGenerativeAI(model="gemini-2.0-flash"), graph=graph, verbose=True, allow_dangerous_requests=True
)
# Load Excel data
df = pd.read_excel(EXCEL_FILE, sheet_name="INTEL_PROCESSORS")

# Fill NaN or None with "N/A" so they don't get skipped
df = df.fillna("N/A")

# Connect to Neo4j
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))


def create_knowledge_graph(tx, row):
    """
    Creates nodes and relationships for a single product row
    """
    # Create the Product node (main entity)
    tx.run(
        """
        MERGE (p:Product {Serial_no: $Serial_no})
        SET p.Product_Name = $Product_Name,
            p.Processor_Number = $Processor_Number,
            p.Launch_date = $Launch_date
        """,
        Serial_no=row["Serial_no"],
        Product_Name=row["Product_Name"],
        Processor_Number=row["Processor_Number"],
        Launch_date=row["Launch_date"],
    )

    # Iterate through each attribute and create relationship
    for col, val in row.items():
        if col in ["Serial_no", "Product_Name", "Processor_Number", "Launch_date"]:
            continue  # already part of Product node

        # Create a generic Attribute node
        tx.run(
            """
            MERGE (a:Attribute {name: $col})
            MERGE (v:Value {value: $val})
            MERGE (a)-[:HAS_VALUE]->(v)
            WITH a, v
            MATCH (p:Product {Serial_no: $Serial_no})
            MERGE (p)-[:HAS_ATTRIBUTE]->(a)
            MERGE (p)-[:HAS_ATTRIBUTE_VALUE {attribute:$col}]->(v)
            """,
            Serial_no=row["Serial_no"],
            col=col,
            val=str(val),  # ensure string type
        )


# Insert all rows into Neo4j
with driver.session() as session:
    for idx, row in df.iterrows():
        session.execute_write(create_knowledge_graph, row.to_dict())
print("✅ Knowledge graph created successfully from Excel data!")
driver.close()
