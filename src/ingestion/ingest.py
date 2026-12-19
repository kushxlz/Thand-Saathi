from ingestion.core import process_person
import common


def handler(event, _ctx):
    people = common.from_ddb(common.table("PEOPLE_TABLE").scan()["Items"])
    return [process_person(p) for p in people]
