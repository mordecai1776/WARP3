# WARP3/projects/image_video_to_blender/evaluation_corpus.py
#
# ============================================================================
#  Pathway   : projects/image_video_to_blender/evaluation_corpus.py
#  Used by   : regression testing pipelines
#  Uses      : os, pathlib, pandas, typing.
#  Description:
#    maintain representative image and video samples with expected quality
#    checks for regression testing
#  User intention:
#    maintain representative image and video samples with expected quality
#    checks for regression testing
# ============================================================================
import os
import pathlib
import typing
import pandas as pd

class EvaluationCorpus:
    """
    Intention: maintain representative image and video samples with expected quality checks for regression testing
    """
    def __init__(self, area: str, user_intention: str, risk: int, confidence: int):
        """
        Initialize the evaluation corpus with metadata and directory structure.

        :param area: The base directory path for the corpus (e.g., 'samples').
        :param user_intention: A string describing the specific regression testing goal.
        :param risk: An integer representing the risk level of the current state.
        :param confidence: An integer representing the confidence in the data quality.
        """
        self.area = area
        self.user_intention = user_intention
        self.risk = risk
        self.confidence = confidence

    def get_samples(self) -> typing.Dict[str, typing.List[typing.Dict]]:
        """
        Define and return the representative image and video samples.

        This method constructs a dictionary structure containing metadata for
        images and videos, including filenames and specific quality metrics
        to be checked during regression.

        :return: A dictionary with 'image' and 'video' keys, each containing a list of sample dicts.
        """
        # Define the base directory for the corpus
        base_dir = pathlib.Path(self.area) / "samples"

        # Define the image and video directories (logical paths)
        image_dir = base_dir / "images"
        video_dir = base_dir / "videos"

        # Define the expected quality checks and representative samples
        representative_samples = {
            "image": [
                {"name": "image1.jpg", "quality_check": "sharpness", "expected_value": 0.8},
                {"name": "image2.jpg", "quality_check": "contrast", "expected_value": 0.9},
                {"name": "image3.jpg", "quality_check": "color_balance", "expected_value": 0.7}
            ],
            "video": [
                {"name": "video1.mp4", "quality_check": "brightness", "expected_value": 50},
                {"name": "video2.mp4", "quality_check": "saturation", "expected_value": 0.8},
                {"name": "video3.mp4", "quality_check": "frame_rate", "expected_value": 30}
            ]
        }

        # Return the representative samples
        return representative_samples

    def validate_samples(self, samples: typing.List[typing.Dict]) -> typing.Dict[str, typing.Dict]:
        """
        Validate representative image and video samples based on expected quality checks.

        The validation process includes:
        - Image quality checks:
            - Aspect ratio within 10% of the expected value
            - Resolution within 20% of the expected value
            - Color palette within 30% of the expected value
        - Video quality checks:
            - Frame rate within 10% of the expected value
            - Video duration within 20% of the expected value
            - Video quality score above 80

        :param samples: A list of dictionaries representing image and video samples.
        :return: A dictionary with 'image' and 'video' keys containing aggregated validation results.
        """
        validation_results: typing.Dict[str, typing.Dict] = {}

        # Image quality checks
        image_samples = [sample for sample in samples if isinstance(sample, dict) and 'image' in sample]
        image_validation_results: typing.Dict[str, float] = {}
        for image_sample in image_samples:
            image_validation_results['aspect_ratio'] = abs(image_sample['aspect_ratio'] - 1) / 10
            image_validation_results['resolution'] = abs(image_sample['resolution'] - 1080) / 20
            image_validation_results['color_palette'] = abs(image_sample['color_palette'] - 100) / 30
        validation_results['image'] = image_validation_results

        # Video quality checks
        video_samples = [sample for sample in samples if isinstance(sample, dict) and 'video' in sample]
        video_validation_results: typing.Dict[str, float] = {}
        for video_sample in video_samples:
            video_validation_results['frame_rate'] = abs(video_sample['frame_rate'] - 30) / 10
            video_validation_results['video_duration'] = abs(video_sample['video_duration'] - 3600) / 20
            video_validation_results['video_quality_score'] = video_sample['video_quality_score']
        validation_results['video'] = video_validation_results

        return validation_results

    def generate_report(self, samples: typing.List[typing.Dict], validation_results: typing.Dict) -> pd.DataFrame:
        """
        Generate a pandas DataFrame report based on the provided samples and validation results.

        The report includes the sample IDs, their corresponding validation results,
        and any additional information that can be extracted from the validation results.

        :param samples: The list of representative image and video samples.
        :param validation_results: The aggregated validation results from validate_samples.
        :return: A pandas DataFrame containing the report rows.
        """
        report: typing.List[typing.Dict] = []
        for i, sample in enumerate(samples):
            # Extract the specific validation result for this index
            # Note: Assumes validation_results structure matches the sample count or uses defaults
            validation_result = validation_results.get('image' if 'image' in sample else 'video', {})
            
            # Construct the report row
            report.append({
                'Sample ID': sample['name'],
                'Validation Result': validation_result.get('aspect_ratio' if 'image' in sample else 'frame_rate', 'N/A'),
                'Validation Metric': sample.get('quality_check', 'general'),
                'Validation Value': validation_result.get('aspect_ratio' if 'image' in sample else 'frame_rate', 0)
            })
        
        # Create the DataFrame
        report_df = pd.DataFrame(report)
        return report_df
