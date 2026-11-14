"""Read-only static entry-support observations, without processor-control injection."""
GDB_HELPERS=r'''
def capture_participant_backing(label):
    binding=profile['participant_contract']
    journal=address('topal_x86_participant_support_v1')
    assert journal==binding['regions']['journal']['start']
    row=dict(journal_start=journal,journal=words(journal,32),regions={})
    for role in ('root','slots'):
        region=binding['regions'][role];start=address(region['symbol'])
        assert start==region['start']
        data=memory(start,region['bytes']);path='participant-'+label+'-'+role+'.bin'
        with open(os.path.join(os.path.dirname(observation_path),path),'wb') as f:f.write(data)
        row['regions'][role]=dict(start=start,bytes=len(data),file=path,sha256=hashlib.sha256(data).hexdigest())
    return row
'''

if __name__=='__main__':
    import image_backing_inspect
    image_backing_inspect.main(tables=True,retained=True,startup_storage=True,participant_backing=True)
