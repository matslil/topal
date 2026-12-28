#!/usr/bin/env topal
use language (version is v0.1)
use library std (version is v0.1)

# TK-KERNEL-LAYERS-001, TK-DEC-861. One committed source selection
# at b14968e64577. Only compare names and Git identities as text.
reviewed is fn () -> List (String, String)
  empty : List (String, String) is Empty
  p1 is empty append ("100644 550223308bb0efd8d163b6dd8750c640b7c137d3", "Cargo.lock")
  p2 is p1 append ("100644 3e2113bc23954d202b9a4ff5f21eb8fc0b77a718", "Cargo.toml")
  p3 is p2 append ("040000 6b38d5fe6c32436c12cd56f80bb6f40e6116925d", "library/std")
  p4 is p3 append ("040000 7e279626bd24a69b7c812826ec14c4bf16daba82", "linux-kernel/kernel")
  p5 is p4 append ("100644 2a45896a0b3c5820755b01e9ecf76e04d7eb13d0", "linux-kernel/labs/qemu/x86_64/manifest.json")
  p6 is p5 append ("100644 36c73f75dd0243c1edd60d188fbb2178e3c77523", "linux-kernel/labs/qemu/x86_64/results/topal-toolchain-gate.json")
  p7 is p6 append ("100644 b7665d1d411b55f380c32ddc667fbfeafa932bb0", "linux-kernel/labs/qemu/x86_64/results/verification.json")
  p8 is p7 append ("100644 2b94dce9f651970ca8043f159f00c38fa01b219e", "linux-kernel/tools/block/x86_64/q35-backing.t")
  p9 is p8 append ("100644 cb632cbd144eed863a39849396f09da67278d82f", "linux-kernel/tools/block/x86_64/q35-delivery.t")
  p10 is p9 append ("100644 43a7e6fdf3aeec8afc6dab2c68561abb94df0195", "linux-kernel/tools/block/x86_64/q35-file.t")
  p11 is p10 append ("100644 500dbec3ad9782268ab4cea362cbeb6a034f90c6", "linux-kernel/tools/block/x86_64/q35-read.t")
  p12 is p11 append ("100644 5a98dd95e1e040d6a14dbb86424ae30f16c7ada3", "linux-kernel/tools/block/x86_64/q35-running.t")
  p13 is p12 append ("040000 395457face48e7456b4e4fd4dd628910b40968d2", "linux-kernel/tools/device-tree")
  p14 is p13 append ("100644 4313eae690a0bfd9dfeecbdbb630736fbfcef2e6", "linux-kernel/tools/tests/x86_64/volume/filesystems/ext4.t")
  p15 is p14 append ("100644 22bf14fe317bd757f07fed9cc50e545abdec51ca", "linux-kernel/tools/tests/x86_64/volume/q35-file.expected.txt")
  p16 is p15 append ("100644 c4c352e6fad6e2803d5e5491de33a79d98ec78e9", "linux-kernel/tools/tests/x86_64/volume/q35-running.expected.txt")
  p17 is p16 append ("100755 1aa413dbb7493f3f538fdf061ad6b1d98582340d", "scripts/run_bounded.py")
  p17 append ("040000 18ee56bdfa38d98a0a97ae9cae9b9e86d04d9cac", "src")

# These categories describe the read path under review. No category
# grants authority or reports a live operation.
Evidence is Enum (SourceReview, Synthetic, Substitute, HostProcess, ObjectLayout, Historical)

# Key, owner, functions, required authority, evidence, basis and open work.
operations is fn () -> List (String, String, String, String, Evidence, String, String)
  empty : List (String, String, String, String, Evidence, String, String) is Empty
  through-pci is empty append (
    "pci", "transport/virtio-pci.t", "block-start, pci-receive, block-layout, block-controller, block-queue-source, running-site",
    "PCI configuration grant and bounded register regions", Synthetic,
    "q35-file.t derives the controller, queue and reset site from one invented capability list",
    "Validate discovery and region ownership on Q35"
  )
  through-board is through-pci append (
    "board", "arch/x86_64/board/q35-root.t", "root-controller, root-queue",
    "PCI identity, generation and disabled queue", Synthetic,
    "q35-read.t",
    "Live PCI observation and interrupt route"
  )
  through-negotiate is through-board append (
    "negotiate", "arch/x86_64/board/q35-storage.t", "storage-negotiation, storage-operation",
    "A retained controller, regions and ordered feature reports", Synthetic,
    "q35-file.t checks the pending write and supplies the 15 feature observations",
    "Verify ordered feature reads and writes with the actual PCI owner"
  )
  through-survey is through-negotiate append (
    "survey", "arch/x86_64/board/q35-storage.t", "storage-survey, storage-field, storage-changed?",
    "Accepted features and a stable queue and device generation", Synthetic,
    "q35-file.t checks the capacity field, a generation change and an extra report",
    "Verify queue geometry and serial access to the selector"
  )
  through-geometry is through-survey append (
    "geometry", "transport/virtio-config.t", "queue-allocation, queue-storage, queue-needed",
    "Stable queue survey and empty population in the selected domain", Synthetic,
    "q35-running.t checks the three queue shapes and withholds a batch after one installation",
    "Confirm each capacity, usable length and start alignment independently"
  )
  through-install is through-geometry append (
    "install", "arch/x86_64/board/q35-storage.t", "storage-publication, publication-buffer, publication-prepared, publication-reference, publication-received, publication-hold",
    "Owned ring buffers and confirmed publication receipts", Synthetic,
    "q35-file.t checks all three references and retains the prefix and prepared part on failure",
    "Verify DMA ownership and release on a failed or partial publication"
  )
  through-activate is through-install append (
    "activate", "arch/x86_64/board/q35-storage.t", "published-activation, activation-field, activation-received, activated-storage, storage-installation",
    "Three published references, original limits and labels, matching final status", Synthetic,
    "q35-file.t checks 18 observations and withholds the installation on a changed label",
    "Verify actual queue activation, buffer lifetime and failure cleanup"
  )
  through-inquiry is through-activate append (
    "inquiry", "transport/virtio-block.t", "selected-identity, installed-inquiry-return, inquiry-observation, inquiry-port",
    "Installed port, original identity ticket and submission token", Synthetic,
    "q35-file.t spends the first token and withholds the serial on loss of the installation",
    "Obtain a device serial from the actual installed queue"
  )
  through-identity is through-inquiry append (
    "identity", "arch/x86_64/board/q35-root.t", "root-disk, root-binding, root-plan, storage-plan",
    "Serial and capacity from a current identification request", Synthetic,
    "q35-file.t checks the returned serial and q35-delivery.t rejects a different identity ticket",
    "Confirm the actual disk before accepting a table"
  )
  through-partition is through-identity append (
    "partition", "drivers/gpt.t", "selected-discovery, selected-discovery-request, discovery-return, discovery-handoff",
    "Bound disk and reserved discovery tickets", Synthetic,
    "q35-file.t checks 34 completed reads and rejects a substituted last page",
    "Read and validate the on-disk table"
  )
  through-discovery is through-partition append (
    "discovery", "arch/x86_64/startup/root.t", "complete-discovery",
    "Current scan, installed queue and pending table page", Synthetic,
    "q35-file.t withholds the final page on loss and retains the drain key",
    "Verify real table delivery and retire the original transfer on withdrawal"
  )
  through-disk is through-discovery append (
    "disk", "arch/x86_64/board/q35-root.t", "root-partition, root-selection",
    "Confirmed controller, serial, capacity and partition number", Synthetic,
    "q35-file.t selects slot 1 after the full array and withholds it on a checksum failure",
    "On-device identity and real partition bounds"
  )
  through-assign is through-disk append (
    "assign", "arch/x86_64/board/q35-storage.t", "reserve-startup, begin-scan, scan-volume",
    "Bound disk session, returned extent and reserved interval", Synthetic,
    "q35-file.t uses the identified disk and completed scan to assign tickets 36 through 48",
    "Prove the extent and spending against actual GPT reads"
  )
  through-grant is through-assign append (
    "grant", "arch/x86_64/board/q35-storage.t", "current-volume, volume-access, discovery-access",
    "Installed queue, assigned volume and current ticket interval", Synthetic,
    "q35-delivery.t checks bounds, capacity and a replaced queue with the same layout",
    "Check the live installation across every hardware receipt"
  )
  through-metadata is through-grant append (
    "metadata", "arch/x86_64/startup/root.t", "preparation-access, complete-preparation, lookup-access, complete-lookup",
    "Original grant during preparation and the correct mount during lookup", Synthetic,
    "q35-file.t checks replay, a shorter grant, a damaged primary and a different mount",
    "Carry the installed queue from live discovery through the last inode read"
  )
  through-mount is through-metadata append (
    "mount", "filesystems/ext4.t", "prepare-selected-root, selected-root-request, root-preparation-return, root-session, root-session-open, root-issue-file",
    "Prepared directory, mount identity and current selection", Synthetic,
    "q35-file.t prepares inode 2 and opens inode 13 through the ordered queue",
    "Read root metadata and open an ordinary file from the actual mount"
  )
  through-descriptor is through-mount append (
    "descriptor", "vfs/descriptors.t", "slots-open-reference, slots-base-reference, slots-io-source, slots-close",
    "Open receipt, live slot and description lifetime", Synthetic,
    "q35-file.t checks two live serials, the first close and the last release",
    "Verify live process ownership and slot reuse after the last close"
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
    "filesystem", "filesystems/ext4.t", "root-file-read, root-retain-read, root-read-collect, root-collection-reply",
    "Mount-bound file load and matching piece receipt", Synthetic,
    "q35-file.t retains a pending bitmap request and checks the file extent and bytes",
    "Confirm the same ordered read on the actual root disk"
  )
  through-schedule is through-filesystem append (
    "schedule", "filesystems/ext4-vfs.t", "drive-delivery, delivery-request, return-delivery",
    "Issuing mount and original file window", Synthetic,
    "q35-file.t issues tickets 44 and 45 across two ordered sectors each",
    "Account for control of the physical queue on completion and cancellation"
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
    "q35-file.t rechecks the board on each poll and receipt for the two file requests",
    "Preserve the live grant through both sectors of each request"
  )
  through-pending is through-access append (
    "pending", "drivers/block-read.t", "block-pending?",
    "Checked byte range with a waiting transfer", Synthetic,
    "q35-running.t distinguishes pending, empty, past-end and final-byte windows",
    "Confirm the live board still grants the selected range at issue"
  )
  through-sector is through-pending append (
    "sector", "transport/virtio-block.t", "virtio-partition, virtio-read, virtio-return",
    "Negotiated logical unit and aligned transport sector range", Synthetic,
    "q35-read.t",
    "Compare the hardware reply with the original aligned request"
  )
  through-pool is through-sector append (
    "pool", "drivers/dma-pool.t", "open-pool, reserve, live-claims, holds?, backing-for, backing-plan, released",
    "One serialized provider with disjoint slots and a fresh label interval", Synthetic,
    "q35-running.t checks live claims and individual placements. q35-backing.t compares the proposals with the full pool and checks slot order after reuse",
    "Prove disjoint backing, exclusive control and physical rollback on failure"
  )
  through-create is through-pool append (
    "create", "transport/virtio-storage.t", "queue-batch, command-batch, next-action, creation-request, created, observe, ready-labels",
    "Current pool and original assignment with exact role, direction, placement and CPU ownership", Synthetic,
    "q35-running.t checks the batch at each request, reply and handoff, including all six creation guarantees and a lost sibling claim",
    "Provide and qualify physical allocations with exact bounds, visibility and disjointness"
  )
  through-buffers is through-create append (
    "buffers", "transport/virtio-block.t", "port-buffers, message-allocation, buffer-supply, port-begin-ordered, distinct-storage?",
    "Provider domain, command, five distinct labels and original limits", Synthetic,
    "q35-running.t reserves a header and reply together and checks another pair with the same queue and token",
    "Account for fresh disjoint storage and every rejected supply"
  )
  through-rollback is through-buffers append (
    "rollback", "transport/virtio-storage.t", "cancellation, release, return-key, failed-action",
    "A confirmed shortage before handoff and a matching report for each slot or CPU buffer", Synthetic,
    "q35-running.t checks each remaining slot during rollback, reverse CPU release, lost backing and stale returns after reuse",
    "Keep the provider obligations until each return succeeds and use retirement after possible exposure"
  )
  through-queue is through-rollback append (
    "queue", "transport/virtio-block.t", "read-session, session-poll, poll-installed, installed-recheck, session-return",
    "Original admission, owned buffer labels and current operation", Synthetic,
    "q35-running.t checks four proposal slots per phase and q35-file.t carries one port through 50 submissions",
    "Physical DMA ownership, ordering and completion"
  )
  through-notify is through-queue append (
    "notify", "arch/x86_64/board/q35-storage.t", "storage-notification, storage-notified?",
    "Unsuppressed notice, current token, domain, source and queue field", Synthetic,
    "q35-file.t requires two queue writes and q35-running.t refuses a stale token",
    "Observe suppression and verify each required write against the live field"
  )
  through-interrupt is through-notify append (
    "interrupt", "transport/virtio-pci.t", "block-interrupt, interrupt-bits",
    "Assigned interrupt owner and current status observation", Synthetic,
    "q35-file.t selects the status field and q35-running.t checks all four status values and a stale wait",
    "Correlate the actual queue signal and configuration change"
  )
  through-configuration is through-interrupt append (
    "configuration", "arch/x86_64/board/q35-storage.t", "storage-interrupt, storage-indications, storage-reads, storage-rechecked",
    "Matching wait and PCI source with current labels and saved queue indication", Synthetic,
    "q35-file.t supplies thirteen running fields and q35-running.t checks mismatches and both continuations",
    "Confirm fresh device observations before returning the used ring"
  )
  through-handoff is through-configuration append (
    "handoff", "transport/virtio-block.t", "session-handoff, installed-release, handoff-consumed",
    "Original range, access grant and completion state", Synthetic,
    "q35-file.t checks two consumed handoffs and uses the returned bitmap port for data",
    "Account for the returned port exactly once even on withdrawal"
  )
  through-receipt is through-handoff append (
    "receipt", "arch/x86_64/startup/volume-read.t", "accept, complete",
    "Pending delivery, installed grant and one terminal handoff", Synthetic,
    "q35-file.t joins production ext4 and the board with synthetic receipts",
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
    "q35-file.t checks both copy offers and uses a synthetic receipt",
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
    "q35-file.t checks offset 3 on both aliases and zero on withdrawal",
    "Observe process result and alias position after a real copy"
  )
  through-withdraw is through-publish append (
    "withdraw", "arch/x86_64/startup/volume-read.t", "accept, complete",
    "Current mount, pending file and admitted reader", Synthetic,
    "q35-file.t withdraws on supply and publication while q35-delivery.t withdraws before a final receipt",
    "Retire the file request while preserving the original transport obligation"
  )
  through-cancel is through-withdraw append (
    "cancel", "transport/virtio-block.t", "reader-cancel, session-handoff, port-drain",
    "Original token and pending key retained by the transport owner", Synthetic,
    "q35-file.t checks drain keys at sectors 33, 2051, 2099, 2055 and 2101",
    "Keep the draining port unavailable until physical cleanup"
  )
  through-reset is through-cancel append (
    "reset", "arch/x86_64/board/q35-storage.t", "storage-reset, storage-reset-result",
    "Original installation, exclusive gateway and indexed reset request", Synthetic,
    "q35-file.t checks the status byte, a missing installation and a stale layout",
    "Verify continued exclusive access and actual device status after admission closes"
  )
  through-retire is through-reset append (
    "retire", "transport/virtio-block.t", "port-stopped, port-retire, port-cleanup, port-reset, port-cleaned, port-cleanup-failure",
    "Exclusive port owner and bounded reset allowance", Synthetic,
    "q35-file.t distinguishes aggregate and tracked return at five boundaries and retains the failed reset",
    "Prove rejected supply recovery, reset and physical reclamation under exclusive ownership"
  )
  through-release is through-retire append (
    "release", "transport/virtio-block.t", "port-settled, port-release, port-released, release-return, port-release-failure, release-label, advance-release",
    "Original allocations after quiescence and settlement of the exact request", Synthetic,
    "q35-running.t checks both reporting modes and returns each slot only on the exact final confirmation",
    "The provider must regain CPU access, remove references and free each allocation exactly once"
  )
  through-host is through-release append (
    "host", "linux-kernel/tools/device-tree/published_directory.py", "compare_text, compare_profiles",
    "Reviewed input modules and isolated hosted output", HostProcess,
    "Hosted interpreter and compiler comparisons",
    "Move remaining generated callers into Topal and preserve independent expectations"
  )
  through-declaration is through-host append (
    "declaration", "src/topal-semantics/src/systems_dma_plan.rs", "check, in_storage_order",
    "Current device lifetime, five ordered claims and independent provider inventory", Synthetic,
    "The split read profile checks each Topal role and direction and retains exact labels, capacity and alignment",
    "Require actual device authority and a fresh opaque buffer identity for every creation"
  )
  through-backing is through-declaration append (
    "backing", "src/topal-compiler/src/systems_dma_storage.rs", "append_initial, split_slots, append_storage, emit_x86_64_split_read_storage",
    "A checked split read plan, private alignment limit and provider budget", ObjectLayout,
    "The compiler places the five checked extents in provider order and preserves both initial entropy pages",
    "Bind and verify the actual block allocation, physical separation and device grant at runtime"
  )
  through-dma is through-backing append (
    "dma", "src/topal-compiler/src/systems_root_encoder_devices.rs", "create_dma_buffer, prepare_dma_buffer_for_device",
    "Opaque provider allocations and the selected device and translation domain", SourceReview,
    "The current x86 encoder checks the two buffers for the entropy device",
    "Qualify the three queue and two message allocations for the block device with rollback"
  )
  through-compiler is through-dma append (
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
