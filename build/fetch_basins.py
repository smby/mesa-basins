import requests, json, sys
B="https://maps.mesaaz.gov/server/rest/services/Transportation/Storm_Features/MapServer/7/query"
feats=[]; off=0
while True:
    r=requests.get(B,params={"where":"1=1","outFields":"OBJECTID,swRETENTION_FACILITYID,swRETENTION_MAINTBY,TransReports_vw_Storm_Lastworked_Export_LastServiced,SHAPE_Area","outSR":4326,"f":"geojson","resultOffset":off,"resultRecordCount":2000,"orderByFields":"OBJECTID","geometryPrecision":6},timeout=120)
    d=r.json(); fs=d.get("features",[])
    feats+=fs; off+=len(fs); print(off,file=sys.stderr)
    if len(fs)<2000: break
json.dump({"type":"FeatureCollection","features":feats},open("data/basins_raw.geojson","w"))
print(len(feats))
