ObjC.import('Vision');
function run(argv){
  var url=$.NSURL.fileURLWithPath(argv[0]);
  var req=$.VNDetectBarcodesRequest.alloc.init;
  var handler=$.VNImageRequestHandler.alloc.initWithURLOptions(url,$.NSDictionary.dictionary);
  var err=Ref();
  var ok=handler.performRequestsError($.NSArray.arrayWithObject(req),err);
  if(ok===false){return 'ERR';}
  var res=req.results, out=[];
  for(var i=0;i<res.count;i++){out.push(ObjC.unwrap(res.objectAtIndex(i).payloadStringValue));}
  return out.join(',');
}
