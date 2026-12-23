"""Offline verification of a private G4 capture using project source.
No archive member is imported, extracted to disk or run as a native process.
"""
from pathlib import Path
import argparse
import sys
import unittest
import zipfile

from collect import PREFIX, Stop, require, sha
from verify_capture import verify_capture

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "diagnostics"))
import baseline
import early_loop
import macho_headers
import plan_30
import prepare_series
import test_cross
import test_handler
import test_handler_series
import test_demand
import test_idle
import test_queue
import test_order
import test_refill
import test_drain
import test_detach
import test_direct
import test_isolation
import test_rejoin
import test_delivery
import test_order46
import test_refill47
import test_depth48
import test_drain49
import test_confirm50
import test_queued51
import test_depth52
import test_isolation53
import test_directdepth54
import test_detachconfirm55
import test_secondrejoin56
import test_seconddelivery57
import test_seconddepth58
import test_secondconfirm59
import test_finaldepth60
import test_postrelease61
import test_countsentinel62
import test_statuswidth63
import test_queuedmember64
import test_predetachdepth65
import test_postdetachdepth66
import test_isolationmembership67
import test_prereceivedepth68
import test_stagereadback69
import test_queueisolation70
import test_milestoneguard71
import test_childlifecycle79
import test_childstatus80
import test_childorder81
import test_childwait90
import test_childstreams91
import test_childpipeline100
import test_childrelay101
import test_childjobjoin110
import test_childjobmatrix111
import test_childdualretry120
import test_childsharedstatus121
import test_childfollowgate126


def exercise(module):
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    result = unittest.TextTestRunner().run(suite)
    require(result.testsRun and result.wasSuccessful() and not result.skipped,
            "Incomplete simulation in " + module.__name__)


def replay(path):
    require(__debug__, "Run without Python optimization so assertions remain active.")
    hashes = verify_capture(path)
    with zipfile.ZipFile(path) as z:
        def read(name):
            key = PREFIX + name
            data = z.read(key)
            require(sha(data) == hashes[key], "Changed after verification: " + name)
            return data

        def checkpoint(stage):
            return read(stage + "/launchd-checkpoint")

        first = checkpoint("s30")
        image = macho_headers.inspect(first)[1]
        for address, _, replacement in plan_30.EDITS:
            require(image.word(address) == replacement, "s30 plan mismatch")
        previous = checkpoint("s31")
        require(prepare_series.build(first) == previous, "s31 differs from rebuild")
        for stage, blob, count, stop in (("s30",first,1,0x7adc), ("s31",previous,16,0x7ae0)):
            img = macho_headers.inspect(blob)[1]
            symbols = baseline.stub_symbols(img)
            for flags in range(4):
                pc = early_loop.simulate(img, symbols, count, flags)
                require(pc == stop, stage + " modeled stop differs from hardware")
            for fault, expected in (("allocate",0xa090), ("worker",0x7ac0), ("stale",0xa268)):
                pc = early_loop.simulate(img, symbols, count, fault=fault)
                require(pc == expected, stage + " missed injected fault " + fault)
            print("%s matched the recorded iBook stop at 0x%08x." % (stage,stop))
        test_cross.image = read("s32/cross-process")
        exercise(test_cross)
        output, exits, _ = test_cross.simulate("", child=5)
        require(exits == [0,0] and "0.32 PASS" in output and "reaped child PID 0x00000005" in output,
                "s32 failed to reproduce the recorded exchange")
        print("s32 matched the recorded clean exit and PID 5 exchange.")
        stages = [
            ("s33", test_handler, 0x7ae4), ("s34", test_handler_series, 0xa438),
            ("s35", test_demand, 0xa434), ("s36", test_idle, 0xa430)
        ]
        for stage, module, reference in stages:
            data = checkpoint(stage)
            require(module.prep.build(previous) == data, stage + " differs from rebuild")
            module.REAL = macho_headers.inspect(data)[1]
            exercise(module)
            pc, _ = module.machine("", 5)
            require(pc == reference, stage + " modeled stop differs from hardware")
            print("%s matched the recorded iBook stop at 0x%08x." % (stage,pc))
            previous = data
        # Each post-capture image builds directly from the verified s36.
        # Only s40, s50, s60, s70, s80, s90, s100, s90, s100 and s110 have separate hardware observations in this series.
        later = [
            ("s37", test_queue, 0xa42c),
            ("s38", test_order, 0xa428),
            ("s39", test_refill, 0xa424),
            ("s40", test_drain, 0xa420),
            ("s41", test_detach, 0x7a84),
            ("s42", test_direct, 0x7504),
            ("s43", test_isolation, 0x7510),
            ("s44", test_rejoin, 0x7acc),
            ("s45", test_delivery, 0x7ad0),
            ("s46", test_order46, 0x7cc4),
            ("s47", test_refill47, 0x7cc8),
            ("s48", test_depth48, 0x7ccc),
            ("s49", test_drain49, 0x7cd0),
            ("s50", test_confirm50, 0x66a0),
            ("s51", test_queued51, 0x66a4),
            ("s52", test_depth52, 0x66a8),
            ("s53", test_isolation53, 0x66ac),
            ("s54", test_directdepth54, 0x9408),
            ("s55", test_detachconfirm55, 0xb6b0),
            ("s56", test_secondrejoin56, 0x157d4),
            ("s57", test_seconddelivery57, 0x157fc),
            ("s58", test_seconddepth58, 0x15844),
            ("s59", test_secondconfirm59, 0x15854),
            ("s60", test_finaldepth60, 0x15858),
            ("s61", test_postrelease61, 0x15900),
            ("s62", test_countsentinel62, 0x15710),
            ("s63", test_statuswidth63, 0x15018),
            ("s64", test_queuedmember64, 0x15874),
            ("s65", test_predetachdepth65, 0x15894),
            ("s66", test_postdetachdepth66, 0x158a4),
            ("s67", test_isolationmembership67, 0x158b4),
            ("s68", test_prereceivedepth68, 0x158c8),
            ("s69", test_stagereadback69, 0x158c8),
            ("s70", test_queueisolation70, 0x158cc),
            ("s71", test_milestoneguard71, 0x158cc),
            ("s79", test_childlifecycle79, 0x158cc),
            ("s80", test_childstatus80, 0x158cc),
            ("s81", test_childorder81, 0x158cc),
            ("s90", test_childwait90, 0x158cc),
            ("s91", test_childstreams91, 0x158cc),
            ("s100", test_childpipeline100, 0x158cc),
            ("s101", test_childrelay101, 0x158cc),
            ("s110", test_childjobjoin110, 0x158cc),
            ("s111", test_childjobmatrix111, 0x158cc),
            ("s120", test_childdualretry120, 0x158cc),
            ("s121", test_childsharedstatus121, 0x158cc),
            ("s126", test_childfollowgate126, 0x158cc),
        ]
        for stage, module, target in later:
            image = macho_headers.inspect(module.prep.build(previous))[1]
            require(all(image.word(a) == word for a, word in module.CODE.items()),
                    stage + " instruction plan mismatch")
            module.REAL = image
            exercise(module)
            pc, _ = module.machine("", 5)
            require(pc == target, stage + " unexpected stop")
            if stage == "s70":
                trace = {}
                module.machine("", 5, trace=trace)
                require(trace["pc"] == 0x158cc and trace["lr"] == 0xa40c and
                        trace["samples"] == [1,1,1,0,0] and trace["isolation_members"] == [0] and
                        trace["pre_detach"] == trace["post_detach"] == trace["pre_receive"] == [1] and
                        trace["repeat_ids"] == [0x5348] and trace["post_depths"] == [0],
                        "s70 queue isolation or final depth check incomplete")
                print("s70 matched the iBook G3 stop at 0x000158cc and LR 0x0000a40c.")
            elif stage in ("s71", "s79", "s80", "s81", "s90", "s91", "s100", "s101", "s110", "s111", "s120", "s121", "s126"):
                require(module.CODE == test_queueisolation70.CODE, stage + " changed the s70 plan")
                print(stage + " retained the s70 diagnostic. Physical reference verification is separate.")
            elif stage == "s61":
                require(module.machine("repeat_after_probe", 5)[0] == 0x156fc and
                        module.machine("post_during_release", 5)[0] == 0x15824,
                        "s61 count failures were not distinguished")
                print("s61 matched its offline target. G4 preparation verified.")
            elif stage == "s60":
                trace = {}
                module.machine("", 5, trace=trace)
                require(trace["lr"] == 0xa40c and trace["samples"] == [1,1,1,0,0] and
                        trace["repeat_ids"] == [0x5348] and trace["repeat_depths"] == [1,0,0] and
                        trace["reconfirmed"] == ["query","release"] and trace["post_depths"] == [0],
                        "s60 queue or membership check incomplete")
                print("s60 matched the recorded iBook stop at 0x00015858 and LR 0x0000a40c.")
            elif stage == "s50":
                trace = {}
                module.machine("", 5, trace=trace)
                require(trace["lr"] == 0xa40c and trace["measured"] == [2,1,0] and
                        trace["confirm"] == ["query","release"], "s50 confirmation incomplete")
                print("s50 matched the recorded iBook stop at 0x000066a0 and LR 0x0000a40c.")
            elif stage == "s40":
                trace = {}
                module.machine("", 5, trace=trace)
                require(trace["lr"] == 0xa40c, "s40 LR differs from the iBook")
                print("s40 matched the recorded iBook stop at 0x0000a420 and LR 0x0000a40c.")
            else:
                print("%s reached offline target 0x%08x." % (stage, pc))
    print("Replay complete. Mach, scheduling and library calls were modeled.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture")
    args = parser.parse_args()
    try:
        replay(args.capture)
    except (OSError, Stop, macho_headers.Error, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
