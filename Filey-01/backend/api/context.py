from flask import current_app


def runtime():
    return current_app.extensions['filey']['runtime']


def media_service():
    return runtime().media_service


def capability(capability_id):
    return runtime().capabilities.require(capability_id)
