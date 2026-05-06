import json
import os
from elasticsearch import Elasticsearch
from setuptools.config.setupcfg import Target

"""
creates new evaluation with a name, FROM a FOLDER source.
the folder source currently contains jsons of the source
ALSO saves everything on an evaluation to a folder of choice if needed
also allows augmentation of the SOURCE FOLDER -> AUGMENTED_JSON
DRAG: METADATA AUGMENTAION - replaces original JSON with JSON that contains aug-metadata

input: source for the evaluation of the search engine
output: elasticsearch evaluation
DRAG: metadata augmentation - changes source JSON to include metadata augmentation
"""

##location of raw json files to insert
JSON_FOLDER = "DATA/sample/Q1"
##location of folder to save all documents as json
SAVE_FOLDER = "DATA/data/0110/json"
##name of the Index we wish to interact with
INDEX_NAME = "version1"
##location to save/read AUGMENTED json files
w


def create_index_reset(es: Elasticsearch) -> None:
    """
    create new or over old evaluation with name INDEX_NAME
    create from folder JSON_FOLDER
    """
    if es.indices.exists(index=INDEX_NAME):
        es.indices.delete(index=INDEX_NAME)
        print(f"Index deleted: {INDEX_NAME}")

    mapping = {
        "mappings": {
            "properties": {
                # 🔹 Existing dataset metadata
                "name": {"type": "text"},
                "alternateName": {"type": "text"},
                "description": {"type": "text"},
                "url": {"type": "keyword"},
                "keywords": {"type": "text"},
                "license": {"type": "keyword"},
                "dateCreated": {"type": "date"},
                "dateModified": {"type": "date"},
                "datePublished": {"type": "date"},
                "additionalType": {"type": "text"},
                "datasetTimeInterval": {"type": "text"},
                "encodingFormat": {"type": "keyword"},
                "legislation": {"type": "text"},
                "@context": {"type": "keyword"},
                "@type": {"type": "keyword"},
                "creator": {
                    "properties": {
                        "name": {"type": "text"},
                        "@type": {"type": "keyword"},
                        "contactPoint": {
                            "properties": {
                                "contactType": {"type": "text"},
                                "telephone": {"type": "keyword"},
                                "@type": {"type": "keyword"},
                            }
                        },
                    }
                },

                # ✅ NEW FIELD for later metadata augmentation
                "augmeta": {
                    "type": "text"
                }
            }
        }
    }

    es.indices.create(index=INDEX_NAME, body=mapping)
    print(f"Index created: {INDEX_NAME}")
def save_index():

def create_aug_jsons():
