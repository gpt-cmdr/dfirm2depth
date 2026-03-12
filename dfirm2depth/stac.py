"""STAC catalog generation for depth grid outputs."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import rasterio

from .config import GridSpec
from .logging_config import get_logger, log_call

logger = get_logger(__name__)


class StacCatalog:
    """Generate STAC items and collections for depth grid outputs."""

    @staticmethod
    @log_call
    def create_item(
        depth_cog: str | Path,
        grid_spec: GridSpec,
        output_dir: str | Path,
    ) -> Path:
        """Create a STAC item for a depth grid COG.

        Requires pystac optional dependency.

        Args:
            depth_cog: Path to depth grid COG.
            grid_spec: Grid specification.
            output_dir: Directory to write STAC JSON.

        Returns:
            Path to STAC item JSON file.
        """
        try:
            import pystac
        except ImportError:
            raise ImportError("pystac required: pip install dfirm2depth[stac]")

        depth_cog = Path(depth_cog)
        output_dir = Path(output_dir)

        # Get bounds in EPSG:4326 for STAC
        with rasterio.open(depth_cog) as src:
            from rasterio.warp import transform_bounds

            bounds_4326 = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
            bbox = list(bounds_4326)

        # Create geometry from bounds
        geometry = {
            "type": "Polygon",
            "coordinates": [
                [
                    [bbox[0], bbox[1]],
                    [bbox[2], bbox[1]],
                    [bbox[2], bbox[3]],
                    [bbox[0], bbox[3]],
                    [bbox[0], bbox[1]],
                ]
            ],
        }

        item = pystac.Item(
            id=depth_cog.stem,
            geometry=geometry,
            bbox=bbox,
            datetime=datetime.now(),
            properties={
                "description": "FEMA DFIRM-derived depth grid",
                "dfirm2depth:version": "0.1.0",
                "dfirm2depth:resolution": grid_spec.resolution,
                "dfirm2depth:crs": str(grid_spec.crs),
                "dfirm2depth:vertical_unit": "feet",
            },
        )

        # Add asset
        item.add_asset(
            "depth",
            pystac.Asset(
                href=str(depth_cog),
                media_type=pystac.MediaType.COG,
                roles=["data"],
                title="Depth Grid",
            ),
        )

        # Save
        item_path = output_dir / f"{depth_cog.stem}.json"
        item.save_object(dest_href=str(item_path))
        logger.info(f"Created STAC item: {item_path}")
        return item_path

    @staticmethod
    @log_call
    def create_collection(
        items: list[Path],
        output_dir: str | Path,
        title: str = "DFIRM Depth Grids",
    ) -> Path:
        """Create a STAC collection from multiple items.

        Args:
            items: List of STAC item JSON paths.
            output_dir: Directory to write collection JSON.
            title: Collection title.

        Returns:
            Path to STAC collection JSON.
        """
        try:
            import pystac
        except ImportError:
            raise ImportError("pystac required: pip install dfirm2depth[stac]")

        output_dir = Path(output_dir)

        collection = pystac.Collection(
            id="dfirm-depth-grids",
            description="Depth grids derived from FEMA DFIRM/NFHL data",
            extent=pystac.Extent(
                spatial=pystac.SpatialExtent(bboxes=[[-180, -90, 180, 90]]),
                temporal=pystac.TemporalExtent(intervals=[[None, None]]),
            ),
            title=title,
        )

        for item_path in items:
            item = pystac.Item.from_file(str(item_path))
            collection.add_item(item)

        collection_path = output_dir / "collection.json"
        collection.save(dest_href=str(output_dir))
        logger.info(f"Created STAC collection: {collection_path}")
        return collection_path
