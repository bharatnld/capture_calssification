from sqlalchemy.orm import Session
from .models import Configuration, Document

class ConfigRepo:
    def upsert(self, db: Session, dataset_name: str, model_prompt: str, example_schema: dict):
        cfg = db.query(Configuration).filter(Configuration.id == "configuration").first()
        if not cfg:
            cfg = Configuration(id="configuration", config_data={})
            db.add(cfg)

        cfg.config_data[dataset_name] = {
            "model_prompt": model_prompt,
            "example_schema": example_schema
        }
        db.commit()
        db.refresh(cfg)
        return cfg

    def fetch(self, db: Session):
        return db.query(Configuration).filter(Configuration.id == "configuration").first()

class DocumentRepo:
    def upsert(self, db: Session, doc_id: str, data: dict):
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            doc = Document(id=doc_id, data=data)
            db.add(doc)
        else:
            doc.data = data
        db.commit()
        db.refresh(doc)
        return doc
