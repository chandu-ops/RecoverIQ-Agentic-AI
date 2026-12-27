from pathlib import Path
from rdflib import Graph,Namespace

NS=Namespace("urn:recoveriq:")
class Knowledge:
    def __init__(self):
        self.graph=Graph().parse(Path(__file__).with_name("ontology.ttl"),format="turtle")
        rows=self.graph.query("""PREFIX r: <urn:recoveriq:>
            SELECT ?category ?action WHERE {
            ?category a r:Failure ; r:suggests ?action .
            ?action a r:Action . }""")
        self.actions={}
        for category,action in rows:
            key=str(category).removeprefix(str(NS))
            if key in self.actions:
                raise ValueError("Conflicting ontology: "+key)
            self.actions[key]=str(action).removeprefix(str(NS))
