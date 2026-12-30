"""Non-sensitive discrepancy locations for evaluation after all model calls."""
from scripts.qualification_runner_v1 import same


def locations(output,reference):
    result=[]
    def visit(a,b,path):
        if same(a,b):
            return
        if type(a) is dict and type(b) is dict:
            # Append only keys known to the trusted contract, never output keys.
            if set(a)-set(b):
                result.append(path+".*")
            for key in sorted(b):
                if key not in a:
                    result.append(path+"."+key)
                else:
                    visit(a[key],b[key],path+"."+key)
        elif type(a) is list and type(b) is list:
            if len(a)!=len(b):
                result.append(path+".length")
            for index,(item,expected) in enumerate(zip(a,b)):
                visit(item,expected,path+"["+str(index)+"]")
        else:
            result.append(path)
    for k in sorted(reference):
        if k not in output:
            result.append(k)
        else:
            visit(output[k],reference[k],k)
    return sorted(set(result))


def allowed_paths(ref):
    def generate(value,path):
        yield path
        if type(value) is dict:
            yield path+".*"
            for k,v in value.items():
                yield from generate(v,path+"."+k)
        if type(value) is list:
            yield path+".length"
            for n,v in enumerate(value):
                yield from generate(v,path+"["+str(n)+"]")
    return {p for k,v in ref.items() for p in generate(v,k)}
