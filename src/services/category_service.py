"""
Category service for managing content categories and processing rules.
"""
from typing import Dict, List, Optional, Any
from sqlalchemy.orm import Session
import json
from datetime import datetime

from src.core.database import SessionLocal, Configuration
from src.core.config import settings


class CategoryService:
    """Service for managing content categories and their processing rules."""
    
    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
        self.category_configs = self._load_category_configs()
    
    def _load_category_configs(self) -> Dict[str, Dict]:
        """Load category configurations from database."""
        configs = {}
        
        # Try to load from database first
        db_configs = self.db.query(Configuration).filter(
            Configuration.category == 'category_rules'
        ).all()
        
        for config in db_configs:
            try:
                configs[config.key] = json.loads(config.value)
            except json.JSONDecodeError:
                print(f"Invalid JSON in category config {config.key}")
        
        # If no configs in database, use defaults
        if not configs:
            configs = self._get_default_category_configs()
            self._save_default_configs(configs)
        
        return configs
    
    def _get_default_category_configs(self) -> Dict[str, Dict]:
        """Get default category configurations."""
        return {
            'children': {
                'name': 'Children',
                'description': 'Family-friendly content for kids',
                'clip_rules': {
                    'min_duration': 15,
                    'max_duration': 45,
                    'preferred_duration': 30,
                    'min_quality_score': 60,
                    'dialogue_density_range': [40, 120],  # words per minute
                    'forbidden_keywords': [
                        'violence', 'scary', 'horror', 'death', 'kill',
                        'blood', 'murder', 'weapon', 'gun', 'knife'
                    ]
                },
                'video_processing': {
                    'target_resolution': '1080x1920',
                    'video_quality': 'high',
                    'audio_volume': {
                        'original': 0.8,
                        'background': 0.2
                    },
                    'subtitle_style': {
                        'font_size': 28,
                        'font_color': 'white',
                        'outline_color': 'black',
                        'position': 'bottom'
                    }
                },
                'content_preferences': {
                    'music_style': 'upbeat',
                    'color_palette': 'bright',
                    'animation_effects': True,
                    'caption_style': 'playful'
                },
                'upload_settings': {
                    'title_templates': [
                        "Fun Kids Movie Moment from {movie_title}! 🎬",
                        "Amazing Children's Film Clip #{clip_id} ✨",
                        "Classic Kids Movie Scene | {movie_title} 🌟"
                    ],
                    'hashtags': [
                        '#KidsMovies', '#FamilyFun', '#ChildrensFilms',
                        '#ClassicMovies', '#FamilyTime'
                    ],
                    'category_id': '22',  # YouTube category
                    'privacy_status': 'public'
                }
            },
            'men': {
                'name': 'Men',
                'description': 'Content appealing to male audiences',
                'clip_rules': {
                    'min_duration': 20,
                    'max_duration': 60,
                    'preferred_duration': 40,
                    'min_quality_score': 50,
                    'dialogue_density_range': [30, 150],
                    'preferred_keywords': [
                        'action', 'adventure', 'sports', 'car', 'fight',
                        'victory', 'challenge', 'strength', 'power', 'win'
                    ]
                },
                'video_processing': {
                    'target_resolution': '1080x1920',
                    'video_quality': 'high',
                    'audio_volume': {
                        'original': 0.9,
                        'background': 0.3
                    },
                    'subtitle_style': {
                        'font_size': 24,
                        'font_color': 'white',
                        'outline_color': 'black',
                        'position': 'bottom'
                    }
                },
                'content_preferences': {
                    'music_style': 'energetic',
                    'color_palette': 'bold',
                    'animation_effects': False,
                    'caption_style': 'bold'
                },
                'upload_settings': {
                    'title_templates': [
                        "Epic Scene from {movie_title} 💪",
                        "Legendary Movie Moment #{clip_id} 🔥",
                        "Powerful Clip | {movie_title} ⚡"
                    ],
                    'hashtags': [
                        '#ActionMovies', '#ClassicFilms', '#MovieScenes',
                        '#PowerfulMoments', '#LegendaryFilms'
                    ],
                    'category_id': '22',
                    'privacy_status': 'public'
                }
            },
            'motivation': {
                'name': 'Motivation',
                'description': 'Inspiring and motivational content',
                'clip_rules': {
                    'min_duration': 25,
                    'max_duration': 60,
                    'preferred_duration': 45,
                    'min_quality_score': 70,
                    'dialogue_density_range': [50, 120],
                    'preferred_keywords': [
                        'dream', 'success', 'achieve', 'overcome', 'triumph',
                        'inspire', 'motivate', 'believe', 'hope', 'strength',
                        'courage', 'determination', 'perseverance', 'victory'
                    ]
                },
                'video_processing': {
                    'target_resolution': '1080x1920',
                    'video_quality': 'high',
                    'audio_volume': {
                        'original': 0.7,
                        'background': 0.4
                    },
                    'subtitle_style': {
                        'font_size': 26,
                        'font_color': 'yellow',
                        'outline_color': 'black',
                        'position': 'center'
                    }
                },
                'content_preferences': {
                    'music_style': 'inspiring',
                    'color_palette': 'warm',
                    'animation_effects': True,
                    'caption_style': 'impactful'
                },
                'upload_settings': {
                    'title_templates': [
                        "Inspiring Message from {movie_title} 🌟",
                        "Motivational Movie Moment #{clip_id} 💪",
                        "Life Lessons | {movie_title} ✨"
                    ],
                    'hashtags': [
                        '#Motivation', '#Inspiration', '#LifeLessons',
                        '#Mindset', '#Success', '#PersonalGrowth'
                    ],
                    'category_id': '22',
                    'privacy_status': 'public'
                }
            },
            'action': {
                'name': 'Action',
                'description': 'High-energy action and adventure content',
                'clip_rules': {
                    'min_duration': 15,
                    'max_duration': 50,
                    'preferred_duration': 35,
                    'min_quality_score': 55,
                    'dialogue_density_range': [20, 100],
                    'preferred_keywords': [
                        'fight', 'chase', 'explosion', 'battle', 'escape',
                        'danger', 'rescue', 'adventure', 'action', 'speed'
                    ]
                },
                'video_processing': {
                    'target_resolution': '1080x1920',
                    'video_quality': 'high',
                    'audio_volume': {
                        'original': 0.85,
                        'background': 0.35
                    },
                    'subtitle_style': {
                        'font_size': 24,
                        'font_color': 'white',
                        'outline_color': 'red',
                        'position': 'bottom'
                    }
                },
                'content_preferences': {
                    'music_style': 'intense',
                    'color_palette': 'dynamic',
                    'animation_effects': True,
                    'caption_style': 'dramatic'
                },
                'upload_settings': {
                    'title_templates': [
                        "Epic Action from {movie_title} 🔥",
                        "Thrilling Movie Scene #{clip_id} ⚡",
                        "Classic Action Sequence | {movie_title} 💥"
                    ],
                    'hashtags': [
                        '#ActionMovies', '#Adventure', '#Thriller',
                        '#ActionScenes', '#ClassicAction'
                    ],
                    'category_id': '22',
                    'privacy_status': 'public'
                }
            },
            'romance': {
                'name': 'Romance',
                'description': 'Romantic and emotional content',
                'clip_rules': {
                    'min_duration': 20,
                    'max_duration': 50,
                    'preferred_duration': 35,
                    'min_quality_score': 65,
                    'dialogue_density_range': [60, 140],
                    'preferred_keywords': [
                        'love', 'romance', 'heart', 'kiss', 'beautiful',
                        'marry', 'forever', 'together', 'soul', 'passion'
                    ]
                },
                'video_processing': {
                    'target_resolution': '1080x1920',
                    'video_quality': 'high',
                    'audio_volume': {
                        'original': 0.8,
                        'background': 0.25
                    },
                    'subtitle_style': {
                        'font_size': 22,
                        'font_color': 'pink',
                        'outline_color': 'white',
                        'position': 'bottom'
                    }
                },
                'content_preferences': {
                    'music_style': 'romantic',
                    'color_palette': 'soft',
                    'animation_effects': True,
                    'caption_style': 'elegant'
                },
                'upload_settings': {
                    'title_templates': [
                        "Beautiful Love Scene from {movie_title} 💕",
                        "Romantic Movie Moment #{clip_id} 💖",
                        "Classic Romance | {movie_title} 🌹"
                    ],
                    'hashtags': [
                        '#Romance', '#LoveStories', '#RomanticMovies',
                        '#ClassicRomance', '#LoveScenes'
                    ],
                    'category_id': '22',
                    'privacy_status': 'public'
                }
            }
        }
    
    def _save_default_configs(self, configs: Dict[str, Dict]):
        """Save default configurations to database."""
        for category, config in configs.items():
            config_entry = Configuration(
                key=category,
                value=json.dumps(config),
                description=f"Processing rules for {category} category",
                category='category_rules'
            )
            self.db.add(config_entry)
        
        self.db.commit()
    
    def get_category_config(self, category: str) -> Optional[Dict]:
        """Get configuration for a specific category."""
        return self.category_configs.get(category)
    
    def get_all_categories(self) -> Dict[str, Dict]:
        """Get all category configurations."""
        return self.category_configs.copy()
    
    def update_category_config(self, category: str, config: Dict) -> bool:
        """Update configuration for a category."""
        if category not in settings.SUPPORTED_CATEGORIES:
            return False
        
        # Update in memory
        self.category_configs[category] = config
        
        # Update in database
        db_config = self.db.query(Configuration).filter(
            Configuration.key == category,
            Configuration.category == 'category_rules'
        ).first()
        
        if db_config:
            db_config.value = json.dumps(config)
            db_config.updated_at = datetime.utcnow()
        else:
            db_config = Configuration(
                key=category,
                value=json.dumps(config),
                description=f"Processing rules for {category} category",
                category='category_rules'
            )
            self.db.add(db_config)
        
        self.db.commit()
        return True
    
    def validate_clip_for_category(self, clip_data: Dict, category: str) -> Dict:
        """
        Validate if a clip meets the requirements for a specific category.
        
        Args:
            clip_data: Dictionary with clip information
            category: Target category
            
        Returns:
            Dictionary with validation results
        """
        config = self.get_category_config(category)
        if not config:
            return {'valid': False, 'reason': f'Unknown category: {category}'}
        
        rules = config.get('clip_rules', {})
        validation_results = {
            'valid': True,
            'score': 100,
            'issues': [],
            'recommendations': []
        }
        
        # Check duration
        duration = clip_data.get('duration', 0)
        min_duration = rules.get('min_duration', 10)
        max_duration = rules.get('max_duration', 60)
        
        if duration < min_duration:
            validation_results['valid'] = False
            validation_results['issues'].append(f'Duration too short: {duration}s < {min_duration}s')
            validation_results['score'] -= 30
        elif duration > max_duration:
            validation_results['valid'] = False
            validation_results['issues'].append(f'Duration too long: {duration}s > {max_duration}s')
            validation_results['score'] -= 20
        
        # Check quality score
        quality_score = clip_data.get('quality_score', 0)
        min_quality = rules.get('min_quality_score', 50)
        
        if quality_score < min_quality:
            validation_results['valid'] = False
            validation_results['issues'].append(f'Quality score too low: {quality_score} < {min_quality}')
            validation_results['score'] -= 25
        
        # Check dialogue density
        dialogue_density = clip_data.get('dialogue_density', 0)
        density_range = rules.get('dialogue_density_range', [0, 200])
        
        if dialogue_density < density_range[0] or dialogue_density > density_range[1]:
            validation_results['issues'].append(
                f'Dialogue density outside range: {dialogue_density} not in {density_range}'
            )
            validation_results['score'] -= 15
        
        # Check content keywords
        scene_description = clip_data.get('scene_description', '').lower()
        
        # Check forbidden keywords
        forbidden_keywords = rules.get('forbidden_keywords', [])
        for keyword in forbidden_keywords:
            if keyword.lower() in scene_description:
                validation_results['valid'] = False
                validation_results['issues'].append(f'Contains forbidden keyword: {keyword}')
                validation_results['score'] -= 40
                break
        
        # Check preferred keywords (bonus points)
        preferred_keywords = rules.get('preferred_keywords', [])
        keyword_matches = sum(1 for keyword in preferred_keywords 
                            if keyword.lower() in scene_description)
        
        if keyword_matches > 0:
            validation_results['score'] += min(20, keyword_matches * 5)
            validation_results['recommendations'].append(
                f'Good content match: {keyword_matches} preferred keywords found'
            )
        
        # Final score adjustment
        validation_results['score'] = max(0, min(100, validation_results['score']))
        
        return validation_results
    
    def get_processing_parameters(self, category: str) -> Dict:
        """Get video processing parameters for a category."""
        config = self.get_category_config(category)
        if not config:
            return {}
        
        return config.get('video_processing', {})
    
    def get_upload_parameters(self, category: str) -> Dict:
        """Get upload parameters for a category."""
        config = self.get_category_config(category)
        if not config:
            return {}
        
        return config.get('upload_settings', {})
    
    def suggest_category_for_clip(self, clip_data: Dict) -> Dict:
        """
        Suggest the best category for a clip based on its characteristics.
        
        Args:
            clip_data: Dictionary with clip information
            
        Returns:
            Dictionary with category suggestion and confidence
        """
        scores = {}
        
        for category in settings.SUPPORTED_CATEGORIES:
            validation = self.validate_clip_for_category(clip_data, category)
            if validation['valid']:
                scores[category] = validation['score']
            else:
                # Penalize invalid clips but still score them
                scores[category] = max(0, validation['score'] - 20)
        
        if not scores:
            return {
                'suggested_category': None,
                'confidence': 0,
                'reason': 'No suitable category found'
            }
        
        # Find best category
        best_category = max(scores, key=scores.get)
        best_score = scores[best_category]
        
        # Calculate confidence based on score gap
        sorted_scores = sorted(scores.values(), reverse=True)
        confidence = best_score
        
        if len(sorted_scores) > 1:
            score_gap = sorted_scores[0] - sorted_scores[1]
            confidence = min(95, best_score + score_gap * 0.5)
        
        return {
            'suggested_category': best_category,
            'confidence': confidence,
            'all_scores': scores,
            'validation': self.validate_clip_for_category(clip_data, best_category)
        }
    
    def get_category_statistics(self) -> Dict:
        """Get statistics about category usage."""
        from src.core.database import Clip
        
        stats = {}
        
        for category in settings.SUPPORTED_CATEGORIES:
            clip_count = self.db.query(Clip).filter(Clip.category == category).count()
            processed_count = self.db.query(Clip).filter(
                Clip.category == category,
                Clip.is_processed == True
            ).count()
            
            avg_quality = self.db.query(Clip).filter(
                Clip.category == category,
                Clip.quality_score.isnot(None)
            ).with_entities(Clip.quality_score).all()
            
            avg_quality_score = 0
            if avg_quality:
                avg_quality_score = sum(score[0] for score in avg_quality) / len(avg_quality)
            
            stats[category] = {
                'total_clips': clip_count,
                'processed_clips': processed_count,
                'processing_rate': (processed_count / clip_count * 100) if clip_count > 0 else 0,
                'average_quality_score': round(avg_quality_score, 1)
            }
        
        return stats
    
    def optimize_category_rules(self, category: str) -> Dict:
        """
        Analyze existing clips to suggest optimizations for category rules.
        
        Args:
            category: Category to optimize
            
        Returns:
            Dictionary with optimization suggestions
        """
        from src.core.database import Clip
        
        # Get clips for this category
        clips = self.db.query(Clip).filter(
            Clip.category == category,
            Clip.quality_score.isnot(None)
        ).all()
        
        if not clips:
            return {'message': 'No clips available for optimization'}
        
        # Analyze successful clips (high quality score)
        successful_clips = [c for c in clips if c.quality_score >= 70]
        
        if not successful_clips:
            return {'message': 'No high-quality clips found for analysis'}
        
        # Calculate optimal parameters
        durations = [c.duration for c in successful_clips if c.duration]
        dialogue_densities = [c.dialogue_density for c in successful_clips if c.dialogue_density]
        
        suggestions = {
            'analyzed_clips': len(successful_clips),
            'current_rules': self.get_category_config(category)['clip_rules'],
            'suggested_improvements': {}
        }
        
        if durations:
            avg_duration = sum(durations) / len(durations)
            min_duration = min(durations)
            max_duration = max(durations)
            
            suggestions['suggested_improvements']['duration'] = {
                'optimal_range': [max(10, min_duration - 5), min(60, max_duration + 5)],
                'preferred_duration': round(avg_duration),
                'current_range': [
                    self.get_category_config(category)['clip_rules']['min_duration'],
                    self.get_category_config(category)['clip_rules']['max_duration']
                ]
            }
        
        if dialogue_densities:
            avg_density = sum(dialogue_densities) / len(dialogue_densities)
            min_density = min(dialogue_densities)
            max_density = max(dialogue_densities)
            
            suggestions['suggested_improvements']['dialogue_density'] = {
                'optimal_range': [max(0, min_density - 10), min(200, max_density + 10)],
                'average_successful': round(avg_density),
                'current_range': self.get_category_config(category)['clip_rules']['dialogue_density_range']
            }
        
        return suggestions
    
    def close(self):
        """Close the database session."""
        if self.db:
            self.db.close()
