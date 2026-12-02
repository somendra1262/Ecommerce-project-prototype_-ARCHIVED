
import typesense

from sqlalchemy import text
from database import SessionLocal


def get_display_value(row):

    # Convert typed database values into human-readable
    # strings for full-text search.

    if row["input_type"] == "NUMERIC":
        value = row["numeric_value"]

        if value is not None:
            value = format(value, "f")

            # Remove trailing zeros only after the decimal point.
            if "." in value:
                value = value.rstrip("0").rstrip(".")

            unit = row["unit"]

            return f"{value} {unit}" if unit else value

    if row["input_type"] == "BOOLEAN":
        value = row["boolean_value"]

        if value is not None:
            return "Yes" if value else "No"

    if row["input_type"] == "PLAIN_TEXT":
        return row["plain_text_value"] or row["display_name"]

    return row["display_name"]


def add_feature(document, feature):

    # Avoid indexing an identical feature more than once.
    if feature not in document["_feature_set"]:
        document["features"].append(feature)
        document["_feature_set"].add(feature)


def build_product_documents():

    with SessionLocal() as db:

        # -----------------------------------------------
        # QUERY 1: Products + their thumbnail images
        # -----------------------------------------------

        products_query = text("""
            SELECT
                p.id,
                p.name,
                pt.name AS product_type,
                thumbnail.image_url AS thumbnail_url

            FROM product p

            JOIN product_type pt
                ON p.product_type_id = pt.id

            JOIN LATERAL (

                SELECT
                    pvi.image_url

                FROM product_variant pv

                JOIN product_variant_images pvi
                    ON pv.id = pvi.variant_id

                WHERE
                    pv.product_id = p.id
                    AND pvi.thumbnail = TRUE

                ORDER BY pv.id, pvi.id

                LIMIT 1

            ) AS thumbnail ON TRUE

            ORDER BY p.id
        """)

        product_rows = db.execute(
            products_query
        ).mappings().all()

        documents = {}

        for row in product_rows:

            product_id = row["id"]

            documents[product_id] = {
                "id": str(product_id),
                "name": row["name"],
                "product_type": row["product_type"],

                # NEW: Thumbnail image URL
                "thumbnail_url": row["thumbnail_url"],

                "features": [],
                "variant_skus": [],
                "_feature_set": set()
            }


        # -----------------------------------------------
        # QUERY 2: Product-level attributes
        # -----------------------------------------------

        product_attributes_query = text("""
            SELECT
                apv.product_id,
                a.name AS attribute_name,
                a.input_type,
                a.unit,
                av.name AS display_name,
                av.plain_text_value,
                av.numeric_value,
                av.boolean_value

            FROM attribute_assigned_product_value apv

            JOIN attribute_value av
                ON apv.attribute_value_id = av.id

            JOIN attribute a
                ON av.attribute_id = a.id

            ORDER BY apv.product_id, a.name
        """)

        product_attribute_rows = db.execute(
            product_attributes_query
        ).mappings().all()

        for row in product_attribute_rows:

            product_id = row["product_id"]

            # Ignore products excluded from Query 1
            # because they have no thumbnail.
            if product_id not in documents:
                continue

            value = get_display_value(row)

            feature = f"{row['attribute_name']}: {value}"

            add_feature(documents[product_id], feature)


        # -----------------------------------------------
        # QUERY 3: Variant-level attributes
        # -----------------------------------------------

        variant_attributes_query = text("""
            SELECT
                pv.product_id,
                pv.id AS variant_id,
                pv.sku,
                pv.name AS variant_name,

                a.name AS attribute_name,
                a.input_type,
                a.unit,

                av.name AS display_name,
                av.plain_text_value,
                av.numeric_value,
                av.boolean_value

            FROM product_variant pv

            LEFT JOIN assigned_variant_attribute ava
                ON pv.id = ava.variant_id

            LEFT JOIN attribute_variant avar
                ON ava.attribute_variant_id = avar.id

            LEFT JOIN attribute a
                ON avar.attribute_id = a.id

            LEFT JOIN attribute_assigned_variant_value aav
                ON ava.id = aav.assigned_variant_attribute_id

            LEFT JOIN attribute_value av
                ON aav.attribute_value_id = av.id

            ORDER BY pv.product_id, pv.id, a.name
        """)

        variant_rows = db.execute(
            variant_attributes_query
        ).mappings().all()


        # Group attributes by their actual variant.
        variants = {}

        for row in variant_rows:

            key = (row["product_id"], row["variant_id"])

            if key not in variants:
                variants[key] = {
                    "product_id": row["product_id"],
                    "sku": row["sku"],
                    "variant_name": row["variant_name"],
                    "features": []
                }

            if row["attribute_name"] is not None:

                value = get_display_value(row)

                feature = f"{row['attribute_name']}: {value}"

                if feature not in variants[key]["features"]:
                    variants[key]["features"].append(feature)


        # Attach variant information to its parent product.
        for variant in variants.values():

            product_id = variant["product_id"]

            # Ignore products excluded from Query 1.
            if product_id not in documents:
                continue

            document = documents[product_id]

            sku = variant["sku"]

            if sku and sku not in document["variant_skus"]:
                document["variant_skus"].append(sku)

            for feature in variant["features"]:

                # Preserve which variant supplied this feature.
                if sku:
                    feature = f"{feature} (SKU: {sku})"

                add_feature(document, feature)


        # -----------------------------------------------
        # FINAL DOCUMENT GENERATION
        # -----------------------------------------------

        final_documents = []

        for document in documents.values():

            del document["_feature_set"]

            final_documents.append(document)

        return final_documents






    
products = build_product_documents()


