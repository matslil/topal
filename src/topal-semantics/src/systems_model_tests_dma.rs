// TOPAL-SYSTEMS-DMA-BUFFER-001, TOPAL-SYSTEMS-DMA-CONSTRUCT-001,
// TOPAL-SYSTEMS-DMA-COMPLETE-001. Layout checks do not transfer ownership.

#[test]
fn dma_initial_fields_fit_the_sealed_buffer_declarations() {
    let [control, payload] = DmaBufferRequest::INITIAL_Q35_VIRTIO_RNG;
    let reference = DmaBufferReferenceRequest::INITIAL_Q35_VIRTIO_RNG_DESCRIPTOR;
    let stores = DmaBufferIntegerStoreRequest::INITIAL_Q35_VIRTIO_RNG_SPLIT_RING;
    assert!(reference.is_well_formed());
    assert!(reference.fits_distinct_buffers(&control, &payload, stores[0].value));
    for store in stores {
        assert!(store.is_well_formed() && store.fits_buffer(&control));
        assert!(!store.fits_buffer(&payload));
    }
    for load in DmaBufferIntegerLoadRequest::INITIAL_Q35_VIRTIO_RNG_USED_RING {
        assert!(load.is_well_formed() && load.fits_buffer(&control));
        assert!(!load.fits_buffer(&payload));
    }
}

#[test]
fn dma_start_alignment_does_not_extend_the_usable_interval() {
    // TOPAL-SYSTEMS-DMA-BUFFER-001, TOPAL-SYSTEMS-DMA-COMPLETE-001.
    // A four-byte header, 256 eight-byte records, then one two-byte field.
    let mut buffer = DmaBufferRequest {
        byte_count: 4 + 256 * 8 + 2,
        alignment_bytes: 4,
        ..DmaBufferRequest::INITIAL_Q35_VIRTIO_RNG[0]
    };
    assert!(buffer.is_well_formed());
    for (offset, width, fits) in [
        (2048, 4, true),
        (2052, 2, true),
        (2052, 4, false),
        (2053, 1, true),
        (2053, 2, false),
        (2054, 1, false),
        (2049, 2, false),
        (2040, 8, false),
    ] {
        let load = DmaBufferIntegerLoadRequest {
            buffer_identity: buffer.buffer_identity,
            offset_bytes: offset,
            width_bytes: width,
            expected_value: 0,
        };
        assert_eq!(load.fits_buffer(&buffer), fits, "{load:?}");
    }
    buffer.alignment_bytes = 3;
    assert!(!buffer.is_well_formed());
    buffer.alignment_bytes = 0;
    assert!(!buffer.is_well_formed());
    buffer.alignment_bytes = 4;
    buffer.byte_count = 0;
    assert!(!buffer.is_well_formed());
}

#[test]
fn dma_layout_alone_cannot_admit_another_allocation_to_the_initial_profile() {
    // TOPAL-SEM-SYSTEMS-001, TOPAL-SYSTEMS-DMA-BUFFER-001.
    let mut candidate = program(SystemsDisposition::Resume);
    validate_systems_program(&candidate).unwrap();
    let request = candidate
        .bootstrap
        .handler
        .operations
        .iter_mut()
        .find_map(|operation| match operation {
            SystemsOperation::CreateDmaBuffer { request } => Some(request),
            _ => None,
        })
        .unwrap();
    request.byte_count -= 1;
    assert!(request.is_well_formed());
    assert_eq!(
        validate_systems_program(&candidate).unwrap_err().code,
        "E-SYSTEMS-DMA-BUFFER"
    );
}

#[test]
fn split_read_direction_is_not_an_initial_entropy_request() {
    // TOPAL-SYSTEMS-DMA-SPLIT-READ-001, TOPAL-SYSTEMS-DMA-BUFFER-001.
    for index in 0..2 {
        let mut candidate = program(SystemsDisposition::Resume);
        let request = candidate
            .bootstrap
            .handler
            .operations
            .iter_mut()
            .filter_map(|operation| match operation {
                SystemsOperation::CreateDmaBuffer { request } => Some(request),
                _ => None,
            })
            .nth(index)
            .unwrap();
        request.direction = DmaDirection::MemoryToDevice;
        assert_eq!(
            validate_systems_program(&candidate).unwrap_err().code,
            "E-SYSTEMS-DMA-BUFFER"
        );
    }
}

#[test]
fn dma_integer_fields_check_both_ends_alignment_and_value_without_wrap() {
    let mut buffer = DmaBufferRequest {
        byte_count: 8192,
        alignment_bytes: 8,
        ..DmaBufferRequest::INITIAL_Q35_VIRTIO_RNG[0]
    };
    for (offset, width, value, fits) in [
        (8191, 1, 255, true),
        (8191, 1, 256, false),
        (8190, 2, 65535, true),
        (8190, 2, 65536, false),
        (8188, 4, u64::from(u32::MAX), true),
        (8188, 4, 1 << 32, false),
        (8184, 8, u64::MAX, true),
        (8183, 8, 1, false),
        (8192, 1, 0, false),
        (u64::MAX - 7, 8, 0, false),
        (0, 0, 0, false),
        (0, 3, 0, false),
        (0, 255, 0, false),
    ] {
        let store = DmaBufferIntegerStoreRequest {
            buffer_identity: buffer.buffer_identity,
            offset_bytes: offset,
            width_bytes: width,
            value,
        };
        let load = DmaBufferIntegerLoadRequest {
            buffer_identity: buffer.buffer_identity,
            offset_bytes: offset,
            width_bytes: width,
            expected_value: value,
        };
        assert_eq!(store.fits_buffer(&buffer), fits, "{store:?}");
        assert_eq!(load.fits_buffer(&buffer), fits, "{load:?}");
        assert!(!store.is_well_formed() && !load.is_well_formed());
    }
    let store = DmaBufferIntegerStoreRequest::INITIAL_Q35_VIRTIO_RNG_SPLIT_RING[0];
    buffer.byte_count = 8;
    assert!(!store.fits_buffer(&buffer));
    buffer.byte_count = 16;
    assert!(store.fits_buffer(&buffer));
    buffer.alignment_bytes = 2;
    assert!(!store.fits_buffer(&buffer));
    buffer.alignment_bytes = 7;
    assert!(!store.fits_buffer(&buffer));
}

#[test]
fn dma_reference_checks_the_destination_and_the_complete_target_interval() {
    let [mut control, mut payload] = DmaBufferRequest::INITIAL_Q35_VIRTIO_RNG;
    control.byte_count = 8192;
    payload.byte_count = 513;
    payload.alignment_bytes = 1;
    let mut binding = DmaBufferReferenceRequest::INITIAL_Q35_VIRTIO_RNG_DESCRIPTOR;
    binding.destination_offset_bytes = 8184;
    assert!(!binding.is_well_formed());
    assert!(binding.fits_distinct_buffers(&control, &payload, 512));
    binding.referenced_offset_bytes = 512;
    assert!(binding.fits_distinct_buffers(&control, &payload, 1));
    for count in [0, 2, u64::MAX] {
        assert!(!binding.fits_distinct_buffers(&control, &payload, count));
    }
    for offset in [513, u64::MAX] {
        binding.referenced_offset_bytes = offset;
        assert!(!binding.fits_distinct_buffers(&control, &payload, 1));
    }
    binding.referenced_offset_bytes = 1;
    assert!(binding.fits_distinct_buffers(&control, &payload, 512));
    for offset in [8183, 8192, u64::MAX - 7] {
        binding.destination_offset_bytes = offset;
        assert!(!binding.fits_distinct_buffers(&control, &payload, 1));
    }
    binding.destination_offset_bytes = 0;
    control.alignment_bytes = 4;
    assert!(!binding.fits_distinct_buffers(&control, &payload, 1));
    binding.width_bytes = 4;
    assert!(!binding.fits_distinct_buffers(&control, &payload, 1));
}

#[test]
fn dma_reference_requires_distinct_matching_identities_in_one_device_and_domain() {
    let [control, mut payload] = DmaBufferRequest::INITIAL_Q35_VIRTIO_RNG;
    let mut binding = DmaBufferReferenceRequest::INITIAL_Q35_VIRTIO_RNG_DESCRIPTOR;
    assert!(!binding.fits_distinct_buffers(&payload, &control, 32));
    payload.device_identity += 1;
    assert!(!binding.fits_distinct_buffers(&control, &payload, 32));
    payload.device_identity = control.device_identity;
    payload.translation_domain_identity += 1;
    assert!(!binding.fits_distinct_buffers(&control, &payload, 32));
    payload.translation_domain_identity = control.translation_domain_identity;
    payload.buffer_identity += 1;
    assert!(!binding.fits_distinct_buffers(&control, &payload, 32));
    binding.referenced_buffer_identity = control.buffer_identity;
    assert!(!binding.fits_distinct_buffers(&control, &control, 32));
    payload.buffer_identity = 0;
    binding.referenced_buffer_identity = 0;
    assert!(!binding.fits_distinct_buffers(&control, &payload, 32));
}
