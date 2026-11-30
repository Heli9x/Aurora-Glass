export const manifest = {
    id: 'music-studio',
    version: '0.1.0',
    label: 'Music Studio',
    mediaTypes: ['music'],
    operations: ['viewer.open'],
    requiredCapabilities: ['filey.audio'],
    requiredPermissions: ['files.read'],
    routes: ['/'],
    slot: 'service-root'
};

export function createSubservice(context){
    return {
        async activate(){
            context.root.innerHTML = '<p class="aurora-status">Music Studio is reserved. The existing Filey music subsystem remains the playback surface.</p>';
        },
        deactivate(){}
    };
}
