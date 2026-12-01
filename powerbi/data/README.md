# Star-schema extracts for Mesquite Range Partners

These CSVs are the import source for `MesquiteRangeKPI.pbip`.

Before refreshing in Power BI Desktop, set the model parameter `DataRoot` to the absolute path of this folder, with a trailing slash. The parameter is shipped as `REPLACE_WITH_ABSOLUTE_PATH_TO_powerbi/data/` because a PBIP file cannot know the machine it will be opened on.

The semantic model, relationships, row-level security roles, and DAX measures are already in the project. This environment cannot execute Power BI Desktop, so the report pages have not been rendered by Desktop. `docs/images/powerbi_executive_mockup.png` and `docs/images/powerbi_variance_mockup.png` are Python mockups of those pages, drawn from the same KPI results.
