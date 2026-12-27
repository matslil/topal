#!/usr/bin/env topal
use language (version is v0.1)
use library std (version is v0.1)

# TK-KERNEL-LAYERS-001, TK-DEC-861. One committed source selection
# at 86ec0837a990. Only compare names and Git identities as text.
reviewed is fn () -> List (String, String)
  empty : List (String, String) is Empty
  p1 is empty append ("100644 550223308bb0efd8d163b6dd8750c640b7c137d3", "Cargo.lock")
  p2 is p1 append ("100644 3e2113bc23954d202b9a4ff5f21eb8fc0b77a718", "Cargo.toml")
  p3 is p2 append ("040000 6b38d5fe6c32436c12cd56f80bb6f40e6116925d", "library/std")
  p4 is p3 append ("040000 5778a220f80cff9caf9f1c066236439b904599e0", "linux-kernel/kernel")
  p5 is p4 append ("100644 2a45896a0b3c5820755b01e9ecf76e04d7eb13d0", "linux-kernel/labs/qemu/x86_64/manifest.json")
  p6 is p5 append ("100644 36c73f75dd0243c1edd60d188fbb2178e3c77523", "linux-kernel/labs/qemu/x86_64/results/topal-toolchain-gate.json")
  p7 is p6 append ("100644 b7665d1d411b55f380c32ddc667fbfeafa932bb0", "linux-kernel/labs/qemu/x86_64/results/verification.json")
  p8 is p7 append ("100644 500dbec3ad9782268ab4cea362cbeb6a034f90c6", "linux-kernel/tools/block/x86_64/q35-read.t")
  p9 is p8 append ("040000 91024ececfc0899bda44521d966e7b0c6f49ad5c", "linux-kernel/tools/device-tree")
  p10 is p9 append ("100755 ea7807cde67ff5bcefd0375565c98633ad1d7b20", "scripts/run_bounded.py")
  p10 append ("040000 da4a412db042762d7562b2cd15fc8c36fabbbff3", "src")

# These categories describe the read path under review. No category
# grants authority or reports a live operation.
Evidence is Enum (SourceReview, Synthetic, Substitute, HostProcess, Historical)

# Key, owner, functions, required authority, evidence, basis and open work.
operations is fn () -> List (String, String, String, String, Evidence, String, String)
  empty : List (String, String, String, String, Evidence, String, String) is Empty
  through-pci is empty append (
    "pci", "transport/virtio-pci.t", "block-start, pci-receive, block-layout, block-controller",
    "PCI configuration grant and bounded register regions", SourceReview,
    "q35-read.t starts with a supplied controller tuple",
    "Validate discovery and region ownership on Q35"
  )
  through-board is through-pci append (
    "board", "arch/x86_64/board/q35-root.t", "root-controller, root-queue",
    "PCI identity, generation and disabled queue", Synthetic,
    "q35-read.t",
    "Live PCI observation and interrupt route"
  )
  through-negotiate is through-board append (
    "negotiate", "arch/x86_64/board/q35-storage.t", "storage-negotiation, storage-survey, storage-activation",
    "Accepted features, confirmed limits and queue geometry", SourceReview,
    "The board check uses fixed queue observations",
    "Confirm the real controller through activation"
  )
  through-install is through-negotiate append (
    "install", "arch/x86_64/board/q35-storage.t", "storage-publication, publication-prepared, publication-received, storage-installation",
    "Owned ring buffers and confirmed publication receipts", SourceReview,
    "ReadSession starts with installation labels",
    "Prove the lifetime of the installed ring and DMA mapping"
  )
  through-identity is through-install append (
    "identity", "arch/x86_64/board/q35-root.t", "root-disk, root-binding, root-plan",
    "Serial and capacity from a current identification request", SourceReview,
    "The scripted root check supplies the serial",
    "Confirm the actual disk before accepting a table"
  )
  through-partition is through-identity append (
    "partition", "drivers/gpt.t", "discover, discovery-request, discovery-return, gpt-partition",
    "Bound disk and reserved discovery tickets", SourceReview,
    "q35-read.t supplies the extent directly",
    "Read and validate the on-disk table"
  )
  through-disk is through-partition append (
    "disk", "arch/x86_64/board/q35-root.t", "root-partition",
    "Confirmed controller, serial, capacity and partition number", Synthetic,
    "q35-read.t selects the partition with an invented extent",
    "On-device identity and real partition bounds"
  )
  through-assign is through-disk append (
    "assign", "arch/x86_64/board/q35-storage.t", "begin-scan, scan-partition, scan-volume",
    "Bound disk session, returned extent and reserved interval", SourceReview,
    "The board double constructs the assignment",
    "Prove the returned extent is from this disk and ticket supply"
  )
  through-grant is through-assign append (
    "grant", "arch/x86_64/board/q35-storage.t", "current-volume, volume-access",
    "Installed queue, assigned volume and current ticket interval", Substitute,
    "VolumeDelivery uses a board double",
    "Use the live grant and preserve its installation across every receipt"
  )
  through-mount is through-grant append (
    "mount", "filesystems/ext4.t", "root-session, root-issue-file",
    "Prepared directory, mount identity and current selection", SourceReview,
    "VolumeDelivery starts with an invented file view",
    "Read root metadata and open an ordinary file from the actual mount"
  )
  through-descriptor is through-mount append (
    "descriptor", "vfs/descriptors.t", "slots-open-reference, slots-base-reference, slots-io-source",
    "Open receipt, live slot and description lifetime", Synthetic,
    "RangeRead uses an inherited table, opens and a duplicate",
    "Connect to the process descriptor owner and verify close and reuse"
  )
  through-capture is through-descriptor append (
    "capture", "arch/x86_64/vfs/range-read.t", "capture, request",
    "Calling table, initial owners and saved read arguments", Synthetic,
    "RangeRead and MountedDelivery",
    "Real syscall entry and live owner snapshot"
  )
  through-window is through-capture append (
    "window", "vfs/immutable-file.t", "ranges-start, ranges-await, ranges-submit, ranges-continue",
    "Current description, file view, position and byte limit", Synthetic,
    "RangeRead.test_delivery_progress",
    "Retain the same owner across blocking and partial completion"
  )
  through-filesystem is through-window append (
    "filesystem", "filesystems/ext4.t", "root-read-offer, root-read-collect, root-collection-reply",
    "Mount-bound file load and matching piece receipt", Substitute,
    "MountedDelivery and VolumeDelivery use the file double",
    "Bind the real extent and data provider to the descriptor"
  )
  through-schedule is through-filesystem append (
    "schedule", "filesystems/ext4-vfs.t", "drive-delivery, delivery-request, return-delivery",
    "Issuing mount and original file window", Synthetic,
    "MountedDelivery.test_schedule",
    "Feed real ext4 observations and account for each outstanding request"
  )
  through-range is through-schedule append (
    "range", "drivers/block-read.t", "selected-read, block-request, block-complete",
    "Region, device generation, ticket and aligned byte limit", Synthetic,
    "BlockRead and ReadSession",
    "Replace fixed bytes with real root disk data"
  )
  through-access is through-range append (
    "access", "arch/x86_64/startup/volume-read.t", "access, recheck",
    "Scheduled request, installed grant and current volume", Synthetic,
    "VolumeDelivery.test_handoff",
    "Admit the request through the real board module"
  )
  through-sector is through-access append (
    "sector", "transport/virtio-block.t", "virtio-partition, virtio-read, virtio-return",
    "Negotiated logical unit and aligned transport sector range", Synthetic,
    "q35-read.t",
    "Compare the hardware reply with the original aligned request"
  )
  through-queue is through-sector append (
    "queue", "transport/virtio-block.t", "read-session, session-poll, session-return",
    "Original admission, owned buffer labels and current operation", Synthetic,
    "ReadSession.test_reply",
    "Physical DMA ownership, ordering, notification and completion"
  )
  through-interrupt is through-queue append (
    "interrupt", "transport/virtio-pci.t", "block-interrupt, interrupt-bits",
    "Assigned interrupt owner and current status observation", SourceReview,
    "ReadSession supplies synthetic signal indications",
    "Correlate the actual queue signal and configuration change"
  )
  through-handoff is through-interrupt append (
    "handoff", "transport/virtio-block.t", "session-handoff, installed-release, handoff-consumed",
    "Original range, access grant and completion state", Synthetic,
    "VolumeDelivery.test_handoff",
    "Account for the returned port exactly once even on withdrawal"
  )
  through-receipt is through-handoff append (
    "receipt", "arch/x86_64/startup/volume-read.t", "accept, complete",
    "Pending delivery, installed grant and one terminal handoff", Synthetic,
    "VolumeDelivery.test_delivery with board and file doubles",
    "One actual port successor for each accepted or rejected receipt"
  )
  through-recheck is through-receipt append (
    "recheck", "filesystems/ext4-vfs.t", "delivery-view",
    "Issuing assignment and fresh provider reply at each boundary", Synthetic,
    "MountedDelivery.test_binding",
    "Prove the live mount stays current at copy and again at return"
  )
  through-copy is through-recheck append (
    "copy", "arch/x86_64/startup/mounted-read.t", "offer, finish",
    "Current descriptor owners and matching destination receipt", Synthetic,
    "VolumeDelivery.test_delivery simulates the copy",
    "Fault-contained user transfer and exact copied prefix"
  )
  through-destination is through-copy append (
    "destination", "arch/x86_64/vfs/range-read.t", "provider-offer, provider-finish",
    "Current owners and the original destination and count", Synthetic,
    "RangeRead.test_provider_delivery",
    "Report any user transfer failure without publishing a false receipt"
  )
  through-publish is through-destination append (
    "publish", "vfs/immutable-file.t", "ranges-recheck, range-confirm, ranges-publish-read",
    "Current proposal, copy evidence and permitted position update", Synthetic,
    "RangeRead.test_provider_delivery",
    "Observe process result and alias position after a real copy"
  )
  through-withdraw is through-publish append (
    "withdraw", "arch/x86_64/startup/volume-read.t", "accept, complete",
    "Current mount, pending file and admitted reader", Synthetic,
    "VolumeDelivery.test_delivery loses the volume before the final receipt",
    "Retire the file request while preserving the original transport obligation"
  )
  through-cancel is through-withdraw append (
    "cancel", "transport/virtio-block.t", "reader-cancel, session-handoff, port-drain",
    "Original token and pending key retained by the transport owner", Synthetic,
    "ReadSession.test_owner and VolumeDelivery.test_handoff",
    "Keep the draining port unavailable until physical cleanup"
  )
  through-retire is through-cancel append (
    "retire", "transport/virtio-block.t", "port-retire, port-cleanup, port-reset, port-cleaned",
    "Exclusive port owner and bounded reset allowance", SourceReview,
    "The ordered cancellation comparison ends at Draining",
    "Confirm reset, release DMA resources and reject late observations"
  )
  through-host is through-retire append (
    "host", "linux-kernel/tools/device-tree/published_directory.py", "compare_text, compare_profiles",
    "Reviewed input modules and isolated hosted output", HostProcess,
    "Hosted interpreter and compiler comparisons",
    "Replace host-generated callers while keeping independent expectations"
  )
  through-compiler is through-host append (
    "compiler", "src/topal-compiler/src/systems_frame_target.rs", "memory_dispatch",
    "Qualified freestanding compiler and image contract", SourceReview,
    "Compiler still includes kernel runtime templates",
    "Identify the linked subset and move policy to Topal owners"
  )
  through-compiler append (
    "boot", "arch/x86_64/toolchain-gate.t", "boot",
    "Bootstrap context, current image and matching source identity", Historical,
    "Previous boot record is stale for this source",
    "Current source-matched boot and live end-to-end read remain unverified"
  )

Report is Union
  MissingQuery
  InputTooLarge
  ChangedSources : List String
  UnexpectedRows
  UnknownOperation
  Operations : List String
  ReadPath : List (String, String, String, String, Evidence, String, String)

select-rows is fn (query : String) -> Report
  rows is operations ()
  empty : List String is Empty
  names is rows fold empty { keys, (key, owner, functions, grant, scope, basis, gap) } keys append key
  query
    = "index" then Operations names
    = "all" then ReadPath rows
    otherwise find-row (query, rows)

find-row is fn (
  query : String, rows : List (String, String, String, String, Evidence, String, String)
) -> Report
  empty : List (String, String, String, String, Evidence, String, String) is Empty
  found is rows fold empty { matches, row } include-row ((matches, query), row)
  found
    Empty then UnknownOperation
    otherwise ReadPath found

include-row is fn (
  (matches : List (String, String, String, String, Evidence, String, String), query : String),
  (key : String, owner : String, functions : String, grant : String, scope : Evidence, basis : String, gap : String)
) -> List (String, String, String, String, Evidence, String, String)
  key = query
    true then matches append (key, owner, functions, grant, scope, basis, gap)
    false then matches

check-row is fn (
  (changed : List String, actual : List String), (identity : String, path : String)
) -> List String
  actual contains-entry (identity concat " " concat path)
    true then changed
    false then changed append path

# Every required row must occur. Only then can comparing counts
# independently exclude duplicates and extra paths.
check-input is fn (query : String, actual : List String) -> Report
  required is reviewed ()
  empty : List String is Empty
  changed is required fold empty { missing, row } check-row ((missing, actual), row)
  changed
    Empty then check-count (query, (entry-count required) = (entry-count actual))
    otherwise ChangedSources changed

check-count is fn (query : String, exact : Boolean) -> Report
  exact
    true then select-rows query
    false then UnexpectedRows

inspect is fn (lines : List String) -> Report
  lines
    Empty then MissingQuery
    Entry (query, actual) then choose-report (query, actual)

choose-report is fn (query : String, actual : List String) -> Report
  query = ""
    true then MissingQuery
    false then check-input (query, actual)

solve is fn (input : String) -> Report
  (entry-count input) > 2048
    true then InputTooLarge
    false then inspect (std text lines input)
