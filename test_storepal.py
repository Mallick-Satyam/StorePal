import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from app import PRODUCTS, Commit, Input, NewProduct, Undo, add_product, commit, parse, reset, state, undo
from domain import interpret


class StorepalTest(unittest.TestCase):
    def test_custom_product_and_multi_item_sale(self):
        add_product(NewProduct(name="Moong dal", price=12000, stock=12, threshold=2, aliases=["green gram"]))
        draft = parse(Input(text="two milk and one soap and 1 kg green gram, cash"))["draft"]
        self.assertEqual(len(draft["items"]), 3)
        result = self.save(draft, "basket-sale")
        self.assertEqual((result["sales"], result["cash"]), (1, 21500))
        self.assertEqual(self.save(draft, "basket-sale")["cash"], 21500)
        stock = {p["name"]: p["stock"] for p in state()["products"]}
        self.assertEqual((stock["Milk"], stock["Bath soap"], stock["Moong dal"]), (22, 29, 11))
        draft["items"][2]["quantity"] = 99
        with self.assertRaises(HTTPException):
            self.save(draft, "oversold-basket")
        self.assertEqual(state()["cash"], 21500)
        result = undo("basket-sale", Undo(operation_id="undo-basket-sale"))
        self.assertEqual(result["cash"], 0)
        self.assertEqual({p["name"]: p["stock"] for p in result["products"]}["Moong dal"], 12)

    def test_voice_catalogue_setup_then_sale(self):
        self.assertTrue(20 <= len(state()["products"]) <= 50)
        draft = parse(Input(text="Add product jaggery, price ₹60.50, also called gud"))["draft"]
        draft = parse(Input(text="12", draft=draft))["draft"]
        self.assertEqual((draft["name"], draft["price"], draft["stock"]), ("Jaggery", 6050, 12))
        self.assertEqual(parse(Input(text="yes", draft=draft))["command"], "confirm")
        add_product(NewProduct(name=draft["name"], price=draft["price"], stock=draft["stock"],
                               threshold=0, aliases=[draft["alias"]]))
        sale = parse(Input(text="two Lay’s and one gud, UPI"))["draft"]
        self.assertEqual(self.save(sale, "voice-catalogue-sale")["upi"], 10050)

    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict("os.environ", {"STOREPAL_DB": str(Path(directory) / "test.sqlite3")}))

    def save(self, draft, operation_id):
        return commit(Commit(operation_id=operation_id, draft=draft))

    def test_sale_delivery_duplicate_and_undo(self):
        draft = interpret("Paanch rupaye wale Parle-G ke do packet, cash", PRODUCTS)["draft"]
        result = self.save(draft, "test-sale")
        self.assertEqual((result["cash"], result["products"][0]["stock"]), (1000, 8))
        self.assertEqual(self.save(draft, "test-sale")["sales"], 1)
        self.assertEqual(state()["products"][0]["stock"], 8)
        delivery = interpret("Five-rupee Parle-G ke do box aaye", PRODUCTS)["draft"]
        delivery = interpret("Chaubees", PRODUCTS, delivery)["draft"]
        self.assertEqual(self.save(delivery, "test-delivery")["products"][0]["stock"], 56)
        for _ in range(2):
            result = undo("test-sale", Undo(operation_id="undo-test-sale"))
            self.assertEqual((result["cash"], result["products"][0]["stock"]), (0, 58))

    def test_ambiguity_and_correction(self):
        draft = interpret("Parle-G ke do packet, cash", PRODUCTS)["draft"]
        self.assertEqual(draft["candidates"], ["parle5", "parle10"])
        with self.assertRaises(HTTPException):
            self.save(draft, "test-ambiguous")
        draft = interpret("₹5", PRODUCTS, draft)["draft"]
        draft = interpret("Do ki jagah teen", PRODUCTS, draft)["draft"]
        self.assertEqual((draft["product_id"], draft["quantity"]), ("parle5", 3))
        self.assertEqual(self.save(draft, "test-corrected")["cash"], 1500)

    def test_multilingual_and_suggestion(self):
        draft = interpret("Five-rupee Parle-G rendu packet, UPI", PRODUCTS)["draft"]
        self.assertEqual((draft["product_id"], draft["quantity"], draft["payment"]), ("parle5", 2, "upi"))
        hindi = interpret("पाँच रुपये वाले पारले जी के दो पैकेट नकद", PRODUCTS)["draft"]
        self.assertEqual((hindi["product_id"], hindi["quantity"]), ("parle5", 2))
        tamil = interpret("ஐந்து ரூபாய் பார்லே ஜி இரண்டு பாக்கெட் ரொக்கம்", PRODUCTS)["draft"]
        self.assertEqual((tamil["product_id"], tamil["quantity"]), ("parle5", 2))
        draft = interpret("Aaj do customers ne ₹10 ragi biscuit poochha", PRODUCTS)["draft"]
        result = self.save(draft, "test-request")
        self.assertEqual((result["sales"], result["suggestion"]["requests"]), (0, 8))
        self.assertEqual(result["suggestion"]["cost"], 4800)
        self.assertEqual(reset()["suggestion"]["requests"], 6)

    def test_regional_sale_commands(self):
        for phrase in (
            "পাঁচ টাকা পার্লে জি দুই প্যাকেট নগদ",
            "ਪੰਜ ਰੁਪਏ ਪਾਰਲੇ ਜੀ ਦੋ ਪੈਕੇਟ ਨਕਦ",
            "ఐదు రూపాయలు పార్లే జీ రెండు ప్యాకెట్లు నగదు",
            "ಐದು ರೂಪಾಯಿ ಪಾರ್ಲೆ ಜಿ ಎರಡು ಪ್ಯಾಕೆಟ್ ನಗದು",
            "അഞ്ച് രൂപ പാർലെ ജി രണ്ട് പാക്കറ്റ് പണം",
        ):
            with self.subTest(phrase=phrase):
                draft = interpret(phrase, PRODUCTS)["draft"]
                self.assertEqual(
                    (draft.get("product_id"), draft.get("quantity"), draft.get("payment")),
                    ("parle5", 2, "cash"),
                )
