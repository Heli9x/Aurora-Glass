class RouteRegistry:
    def __init__(self):
        self.routes = []

    def route(self, rule, **options):
        def decorator(view):
            self.routes.append((rule, view, options))
            return view
        return decorator

    def get(self, rule, **options):
        return self.route(rule, methods=['GET'], **options)

    def post(self, rule, **options):
        return self.route(rule, methods=['POST'], **options)

    def put(self, rule, **options):
        return self.route(rule, methods=['PUT'], **options)

    def patch(self, rule, **options):
        return self.route(rule, methods=['PATCH'], **options)

    def delete(self, rule, **options):
        return self.route(rule, methods=['DELETE'], **options)

    def register(self, flask_app):
        for rule, view, options in self.routes:
            flask_app.add_url_rule(
                rule,
                endpoint=view.__name__,
                view_func=view,
                **options,
            )


routes = RouteRegistry()
