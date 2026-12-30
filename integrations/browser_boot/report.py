"""Composite with new roots, while checking all stopped roots remain unused."""
from pathlib import Path
from integrations.browser_boot.queue import assert_unused
from integrations.ux9.queue import baseline
from integrations.targeted.report import combine as original
from scripts.vps_campaign import require


def combine(primary,browser,retry,targets,wave,video,rates,fields,handover,migration,old_recovery,old_ux,old_v10_recovery,old_v10_ux,recovery,ux):
    paths = list(map(Path,(primary,browser,retry,targets,wave,video,rates,fields,handover,migration,old_recovery,old_ux,old_v10_recovery,old_v10_ux,recovery,ux)))
    require(len({p.resolve() for p in paths}) == len(paths), "Overlapping comparison roots")
    first, second = baseline([paths[i] for i in (0,1,3,4)])
    assert_unused(paths[10],first,second)
    assert_unused(paths[11],first,second,ux_root=True)
    assert_unused(paths[12],first,second)
    assert_unused(paths[13],first,second,ux_root=True)
    result = original(*paths[:10],*paths[14:])
    result["kind"] = "composite-browser-boot-v11"
    return result
