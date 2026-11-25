"""Compatibility entry point for the noninvasive Explorer service installer.

Use --ricgraph-root PATH --service NAME.service --restart. This installer no
longer edits the Ricgraph checkout; it writes only an external user-service
drop-in. The installed ricgraph-topics-install-explorer command is equivalent.
"""

from ricgraph_topics.explorer.install import install, main


if __name__ == '__main__':
    main()
