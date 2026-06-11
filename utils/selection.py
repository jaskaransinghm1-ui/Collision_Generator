from contextlib import contextmanager


def capture_selection(context):
    """
    Snapshot the current selection and active object.
    """

    return {
        'selected': list(context.selected_objects),
        'active': context.view_layer.objects.active,
    }


def restore_selection(context, snapshot):
    """
    Restore a selection snapshot, skipping objects
    that were deleted in between.
    """

    for obj in list(context.selected_objects):
        obj.select_set(False)

    for obj in snapshot['selected']:
        try:
            obj.select_set(True)
        except ReferenceError:
            continue

    active = snapshot['active']

    try:
        if active is not None:
            active.name  # raises ReferenceError if deleted

        context.view_layer.objects.active = active

    except ReferenceError:
        context.view_layer.objects.active = None


@contextmanager
def preserved_selection(context):
    """
    Whatever happens inside, the user's selection
    and active object survive.
    """

    snapshot = capture_selection(context)

    try:
        yield
    finally:
        restore_selection(context, snapshot)
