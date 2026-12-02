import typesense
from search_document import products

client = typesense.Client({
  'nodes': [{
    'host': 'localhost', # For Typesense Cloud use xxx.a1.typesense.net
    'port': '8108',      # For Typesense Cloud use 443
    'protocol': 'http'   # For Typesense Cloud use https
  }],
  'api_key': 'qPDW3qJ4BahvNxJePaNfo7YBfbzuy0iJpdDB9gPp5vpJzdYl',
  'connection_timeout_seconds': 4
})


client.collections["products"].delete()
products_collection={"name":"products","fields":[{"name":"name","type":"string"},
{"name":"product_type","type":"string","facet":True},
{"name":"features","type":"string[]"},
{"name":"variant_skus","type":"string[]","optional":True}]}
client.collections.create(products_collection)
results = client.collections["products"].documents.import_(products,{"action": "upsert"})
