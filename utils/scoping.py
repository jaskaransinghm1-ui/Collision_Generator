from ..validators.duplicate_validator import (
    find_source_object,
)


def scoped_sources(context, target):
    """
    Source meshes the generate / validate actions act on,
    per the Target enum. Returns (sources, unresolved):
    `unresolved` counts selected collisions whose source
    couldn't be found (SELECTED scope only).

      SELECTED   -> selected source meshes; selected
                    COLLISIONS resolve back to their source
      COLLECTION -> every source under the active
                    collection (and its children)
      SCENE      -> every source in the scene
    """

    if target == 'SELECTED':

        sources = []
        seen_names = set()
        unresolved = 0

        for obj in context.selected_objects:

            if obj.get("CGP_COLLISION", False):

                source = find_source_object(obj, context.scene)

                if source is None:
                    unresolved += 1
                    continue

            elif obj.type == 'MESH':
                source = obj

            else:
                continue

            if source.name not in seen_names:
                seen_names.add(source.name)
                sources.append(source)

        return sources, unresolved

    if target == 'COLLECTION':
        pool = (
            context.collection or context.scene.collection
        ).all_objects
    else:
        pool = context.scene.objects

    sources = [
        obj for obj in pool
        if obj.type == 'MESH'
        and not obj.get("CGP_COLLISION", False)
    ]

    return sources, 0


def scoped_collisions(context, target):
    """
    Collision objects the manage actions act on, per the
    Target enum (see scoped_sources for the scopes).
    """

    if target == 'SELECTED':

        from ..validators.duplicate_validator import (
            find_existing_collisions,
        )

        sources, _unresolved = scoped_sources(context, target)

        collisions = []

        for source in sources:
            collisions.extend(find_existing_collisions(source))

        return collisions

    if target == 'COLLECTION':
        pool = (
            context.collection or context.scene.collection
        ).all_objects
    else:
        pool = context.scene.objects

    return [
        obj for obj in pool
        if obj.get("CGP_COLLISION", False)
    ]
