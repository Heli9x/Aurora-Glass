export const manifest = {
    id: 'photo-lab',
    version: '0.1.0',
    label: 'Photo Lab',
    mediaTypes: ['photos'],
    operations: ['viewer.open'],
    requiredCapabilities: ['filey.photo'],
    requiredPermissions: ['files.read'],
    routes: ['/'],
    slot: 'service-root'
};

export function createSubservice(context){
    return {
        async activate(){
            context.root.innerHTML = '<p class="aurora-status">Photo Lab is reserved. The existing Filey photo viewer remains the derivative surface.</p>';
        },
        deactivate(){}
    };
}
