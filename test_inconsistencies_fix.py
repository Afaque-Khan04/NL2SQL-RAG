"""
Unit test script verifying fixes for architectural inconsistencies 1-4.
"""

import unittest
from services.semantic_search_service import SemanticSearchService
from db.models import Region, Category, Product
from main import app


class TestInconsistenciesFix(unittest.TestCase):

    def test_chroma_cosine_metadata(self):
        """Verify Chroma collection is configured with cosine distance metric."""
        service = SemanticSearchService()
        collection = service.collection
        metadata = collection.metadata
        self.assertIsNotNone(metadata)
        self.assertEqual(metadata.get("hnsw:space"), "cosine")

    def test_orm_passive_deletes_and_no_orphan_cascade(self):
        """Verify ORM relationships use passive_deletes=True and no delete-orphan cascades."""
        for model_cls, rel_attr in [(Region, 'sales'), (Category, 'products'), (Product, 'sales')]:
            rel_prop = getattr(model_cls, rel_attr).property
            # Check passive_deletes is enabled
            self.assertTrue(
                rel_prop.passive_deletes,
                f"{model_cls.__name__}.{rel_attr} must have passive_deletes=True"
            )
            # Check delete-orphan cascade is NOT present
            cascade = rel_prop.cascade
            self.assertNotIn(
                "delete-orphan",
                cascade,
                f"{model_cls.__name__}.{rel_attr} must not have delete-orphan cascade"
            )

    def test_cors_middleware_spec_compliance(self):
        """Verify CORSMiddleware has allow_credentials=False with wildcard origins."""
        cors_middlewares = [
            m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware"
        ]
        self.assertTrue(len(cors_middlewares) > 0, "CORSMiddleware missing from app")
        kwargs = cors_middlewares[0].kwargs
        self.assertFalse(
            kwargs.get("allow_credentials"),
            "CORSMiddleware allow_credentials must be False when allow_origins is '*'"
        )


if __name__ == "__main__":
    unittest.main()
