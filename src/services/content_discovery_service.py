"""
Enhanced content discovery service for finding popular, famous, and safe content.
"""
import os
import json
import requests
import asyncio
from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from src.core.database import SessionLocal, Movie, Clip
from src.core.config import settings
from src.services.claude_service import ClaudeService


class ContentDiscoveryService:
    """Enhanced service for discovering popular, famous, and safe video content."""
    
    def __init__(self, db: Optional[Session] = None):
        self.db = db or SessionLocal()
        self.claude_service = ClaudeService()
        
        # Famous movie scenes database (curated list)
        self.famous_scenes_db = self._load_famous_scenes_database()
        
        # Content safety thresholds
        self.safety_thresholds = {
            'adult_content_threshold': 0.8,  # High confidence threshold for adult content
            'violence_threshold': 0.7,
            'inappropriate_language_threshold': 0.6,
            'minimum_safety_score': 0.8  # Minimum score to pass safety check
        }
    
    def _load_famous_scenes_database(self) -> Dict:
        """Load database of famous movie scenes and quotes."""
        return {
            # Classic movie scenes that are widely recognized
            'casablanca': {
                'movie_title': 'Casablanca',
                'year': 1942,
                'famous_quotes': [
                    "Here's looking at you, kid",
                    "Play it again, Sam",
                    "We'll always have Paris",
                    "Louis, I think this is the beginning of a beautiful friendship"
                ],
                'iconic_scenes': [
                    {'description': 'Airport farewell scene', 'approximate_time': '6000-6180'},
                    {'description': 'La Marseillaise scene', 'approximate_time': '4200-4380'},
                    {'description': 'As Time Goes By piano scene', 'approximate_time': '2400-2520'}
                ],
                'popularity_score': 95,
                'cultural_impact': 'extremely_high'
            },
            'citizen_kane': {
                'movie_title': 'Citizen Kane',
                'year': 1941,
                'famous_quotes': [
                    "Rosebud",
                    "If you hadn't been very rich, you would have been a very unhappy man"
                ],
                'iconic_scenes': [
                    {'description': 'Opening Xanadu sequence', 'approximate_time': '0-300'},
                    {'description': 'Rosebud revelation', 'approximate_time': '6900-7020'},
                    {'description': 'Hall of mirrors scene', 'approximate_time': '5400-5520'}
                ],
                'popularity_score': 90,
                'cultural_impact': 'extremely_high'
            },
            'night_of_living_dead': {
                'movie_title': 'Night of the Living Dead',
                'year': 1968,
                'famous_quotes': [
                    "They're coming to get you, Barbara",
                    "When there's no more room in hell, the dead will walk the earth"
                ],
                'iconic_scenes': [
                    {'description': 'Cemetery opening scene', 'approximate_time': '0-600'},
                    {'description': 'First zombie encounter', 'approximate_time': '900-1080'},
                    {'description': 'Basement argument scene', 'approximate_time': '3600-3780'}
                ],
                'popularity_score': 85,
                'cultural_impact': 'high',
                'content_warnings': ['violence', 'horror', 'disturbing_imagery']
            },
            'his_girl_friday': {
                'movie_title': 'His Girl Friday',
                'year': 1940,
                'famous_quotes': [
                    "He can lie at a hundred and twenty words a minute",
                    "The last man who said that to me was Archie Leach"
                ],
                'iconic_scenes': [
                    {'description': 'Fast-paced newsroom dialogue', 'approximate_time': '1800-2100'},
                    {'description': 'Phone booth scene', 'approximate_time': '4500-4680'},
                    {'description': 'Final reconciliation', 'approximate_time': '5400-5580'}
                ],
                'popularity_score': 80,
                'cultural_impact': 'high'
            }
        }
    
    async def analyze_clip_popularity_and_safety(self, clip: Clip) -> Dict[str, Any]:
        """
        Comprehensive analysis of clip popularity, fame, and content safety.
        
        Args:
            clip: Clip object to analyze
            
        Returns:
            Dictionary with popularity, safety, and recommendation data
        """
        analysis_results = {
            'popularity_analysis': {},
            'safety_analysis': {},
            'fame_analysis': {},
            'recommendations': {},
            'overall_score': 0,
            'approved_for_upload': False
        }
        
        try:
            # 1. Analyze for famous scenes
            fame_analysis = await self._analyze_scene_fame(clip)
            analysis_results['fame_analysis'] = fame_analysis
            
            # 2. Check content safety and age appropriateness
            safety_analysis = await self._analyze_content_safety(clip)
            analysis_results['safety_analysis'] = safety_analysis
            
            # 3. Analyze viral/popularity potential
            popularity_analysis = await self._analyze_popularity_potential(clip)
            analysis_results['popularity_analysis'] = popularity_analysis
            
            # 4. Generate recommendations
            recommendations = self._generate_content_recommendations(
                fame_analysis, safety_analysis, popularity_analysis
            )
            analysis_results['recommendations'] = recommendations
            
            # 5. Calculate overall score and approval
            overall_score, approved = self._calculate_overall_approval(
                fame_analysis, safety_analysis, popularity_analysis
            )
            analysis_results['overall_score'] = overall_score
            analysis_results['approved_for_upload'] = approved
            
            return analysis_results
            
        except Exception as e:
            print(f"Error analyzing clip {clip.id}: {e}")
            return {
                'error': str(e),
                'approved_for_upload': False,
                'overall_score': 0
            }
    
    async def _analyze_scene_fame(self, clip: Clip) -> Dict[str, Any]:
        """Analyze if the clip contains famous/iconic scenes."""
        fame_analysis = {
            'is_famous_scene': False,
            'fame_score': 0,
            'matching_scenes': [],
            'cultural_significance': 'unknown',
            'quote_matches': []
        }
        
        try:
            # Check against famous scenes database
            movie_key = clip.movie.title.lower().replace(' ', '_').replace("'", "")
            
            if movie_key in self.famous_scenes_db:
                movie_data = self.famous_scenes_db[movie_key]
                fame_analysis['fame_score'] = movie_data.get('popularity_score', 0)
                fame_analysis['cultural_significance'] = movie_data.get('cultural_impact', 'unknown')
                
                # Check for famous quotes in subtitle text
                if clip.movie.subtitle_path and os.path.exists(clip.movie.subtitle_path):
                    subtitle_text = self._extract_clip_subtitle_text(clip)
                    if subtitle_text:
                        for quote in movie_data.get('famous_quotes', []):
                            if quote.lower() in subtitle_text.lower():
                                fame_analysis['quote_matches'].append(quote)
                                fame_analysis['is_famous_scene'] = True
                
                # Check for iconic scenes by time matching
                clip_start_minutes = clip.start_time // 60
                for scene in movie_data.get('iconic_scenes', []):
                    scene_time_range = scene.get('approximate_time', '0-0')
                    if '-' in scene_time_range:
                        start_sec, end_sec = map(int, scene_time_range.split('-'))
                        scene_start_minutes = start_sec // 60
                        scene_end_minutes = end_sec // 60
                        
                        # Check if clip overlaps with iconic scene (within 2 minutes)
                        if abs(clip_start_minutes - scene_start_minutes) <= 2:
                            fame_analysis['matching_scenes'].append(scene['description'])
                            fame_analysis['is_famous_scene'] = True
            
            # Use AI to analyze cultural significance if Claude is available
            if self.claude_service.is_enabled():
                ai_fame_analysis = await self._ai_analyze_scene_fame(clip)
                fame_analysis.update(ai_fame_analysis)
            
            return fame_analysis
            
        except Exception as e:
            print(f"Error analyzing scene fame: {e}")
            return fame_analysis
    
    async def _analyze_content_safety(self, clip: Clip) -> Dict[str, Any]:
        """Comprehensive content safety analysis including 18+ detection."""
        safety_analysis = {
            'is_safe': True,
            'age_rating': 'G',  # G, PG, PG-13, R, X
            'content_warnings': [],
            'safety_score': 1.0,
            'adult_content_detected': False,
            'violence_level': 'none',
            'language_appropriateness': 'clean',
            'sexual_content_detected': False,
            'drug_alcohol_content': False,
            'platform_compliance': {
                'youtube': True,
                'instagram': True,
                'tiktok': True
            }
        }
        
        try:
            # AI-powered content safety analysis
            if self.claude_service.is_enabled():
                ai_safety = await self._ai_analyze_content_safety(clip)
                safety_analysis.update(ai_safety)
            
            # Rule-based safety checks
            rule_safety = self._rule_based_safety_check(clip)
            
            # Combine AI and rule-based results
            safety_analysis = self._combine_safety_analyses(safety_analysis, rule_safety)
            
            # Determine final age rating and platform compliance
            safety_analysis = self._determine_age_rating_and_compliance(safety_analysis)
            
            return safety_analysis
            
        except Exception as e:
            print(f"Error analyzing content safety: {e}")
            # Err on the side of caution
            return {
                'is_safe': False,
                'age_rating': 'R',
                'safety_score': 0.0,
                'error': str(e),
                'platform_compliance': {
                    'youtube': False,
                    'instagram': False,
                    'tiktok': False
                }
            }
    
    async def _ai_analyze_content_safety(self, clip: Clip) -> Dict[str, Any]:
        """Use Claude AI for detailed content safety analysis."""
        subtitle_text = self._extract_clip_subtitle_text(clip)
        
        # Enhanced prompt for 18+ content detection
        safety_prompt = f"""Analyze this movie clip for content safety and age appropriateness:

Movie: {clip.movie.title} ({clip.movie.year if clip.movie.year else 'Unknown'})
Scene Description: {clip.scene_description or 'Not provided'}
Dialogue: {subtitle_text or 'No dialogue available'}
Duration: {clip.duration} seconds

Perform comprehensive content analysis for:

1. ADULT/SEXUAL CONTENT (18+ Detection):
   - Sexual themes, nudity, suggestive content
   - Romantic/intimate scenes appropriateness
   - Adult language or innuendo

2. VIOLENCE CONTENT:
   - Level of violence (none, mild, moderate, intense, graphic)
   - Type of violence (cartoon, realistic, gore)
   - Context of violence (comedy, drama, horror)

3. LANGUAGE APPROPRIATENESS:
   - Profanity level (none, mild, moderate, strong)
   - Hate speech or offensive language
   - Context and frequency of inappropriate language

4. SUBSTANCE USE:
   - Alcohol, drugs, smoking depiction
   - Context (casual, problematic, educational)

5. DISTURBING CONTENT:
   - Horror elements, scary imagery
   - Psychological distress themes
   - Death or injury depictions

Provide response in JSON format:
{{
  "adult_content_score": 0.0-1.0,
  "violence_score": 0.0-1.0,
  "language_score": 0.0-1.0,
  "substance_score": 0.0-1.0,
  "disturbing_score": 0.0-1.0,
  "age_rating": "G|PG|PG-13|R|X",
  "content_warnings": ["warning1", "warning2"],
  "safety_concerns": ["concern1", "concern2"],
  "platform_suitability": {{"youtube": true/false, "instagram": true/false, "tiktok": true/false}},
  "detailed_analysis": "Explanation of content assessment",
  "recommendation": "approve|review|reject"
}}

Be strict about 18+ content detection - err on the side of caution for platform safety."""
        
        try:
            ai_response = await self.claude_service._query_claude(safety_prompt)
            
            # Parse AI response
            import re
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                ai_results = json.loads(json_match.group())
                
                # Convert AI results to our format
                return {
                    'adult_content_detected': ai_results.get('adult_content_score', 0) > 0.3,
                    'sexual_content_detected': ai_results.get('adult_content_score', 0) > 0.5,
                    'violence_level': self._score_to_violence_level(ai_results.get('violence_score', 0)),
                    'language_appropriateness': self._score_to_language_level(ai_results.get('language_score', 0)),
                    'drug_alcohol_content': ai_results.get('substance_score', 0) > 0.4,
                    'content_warnings': ai_results.get('content_warnings', []),
                    'safety_score': 1.0 - max(
                        ai_results.get('adult_content_score', 0),
                        ai_results.get('violence_score', 0),
                        ai_results.get('language_score', 0)
                    ),
                    'age_rating': ai_results.get('age_rating', 'PG-13'),
                    'ai_recommendation': ai_results.get('recommendation', 'review'),
                    'detailed_analysis': ai_results.get('detailed_analysis', ''),
                    'platform_compliance': ai_results.get('platform_suitability', {})
                }
            
        except Exception as e:
            print(f"Error in AI safety analysis: {e}")
        
        return {}
    
    def _rule_based_safety_check(self, clip: Clip) -> Dict[str, Any]:
        """Rule-based content safety checking using keyword analysis."""
        safety_data = {
            'flagged_keywords': [],
            'violence_indicators': [],
            'adult_indicators': [],
            'language_flags': []
        }
        
        # Get text content
        subtitle_text = self._extract_clip_subtitle_text(clip)
        scene_text = clip.scene_description or ""
        all_text = f"{subtitle_text or ''} {scene_text}".lower()
        
        # Keyword lists for safety checking
        adult_keywords = [
            'sex', 'sexual', 'nude', 'naked', 'intimate', 'seduction', 'erotic',
            'bedroom', 'lingerie', 'passionate', 'lust', 'desire', 'arousal'
        ]
        
        violence_keywords = [
            'kill', 'murder', 'death', 'blood', 'weapon', 'gun', 'knife', 'sword',
            'fight', 'battle', 'war', 'violence', 'attack', 'assault', 'torture'
        ]
        
        strong_language = [
            'damn', 'hell', 'bastard', 'bitch', 'ass', 'shit', 'fuck', 'goddamn'
        ]
        
        # Check for keyword matches
        for keyword in adult_keywords:
            if keyword in all_text:
                safety_data['adult_indicators'].append(keyword)
        
        for keyword in violence_keywords:
            if keyword in all_text:
                safety_data['violence_indicators'].append(keyword)
        
        for keyword in strong_language:
            if keyword in all_text:
                safety_data['language_flags'].append(keyword)
        
        return safety_data
    
    def _combine_safety_analyses(self, ai_safety: Dict, rule_safety: Dict) -> Dict[str, Any]:
        """Combine AI and rule-based safety analyses."""
        combined = ai_safety.copy()
        
        # Enhance with rule-based findings
        if rule_safety.get('adult_indicators'):
            combined['adult_content_detected'] = True
            combined.setdefault('content_warnings', []).extend(['adult_themes'])
        
        if rule_safety.get('violence_indicators'):
            if combined.get('violence_level', 'none') == 'none':
                combined['violence_level'] = 'mild'
            combined.setdefault('content_warnings', []).extend(['violence'])
        
        if rule_safety.get('language_flags'):
            if combined.get('language_appropriateness') == 'clean':
                combined['language_appropriateness'] = 'mild'
            combined.setdefault('content_warnings', []).extend(['language'])
        
        return combined
    
    def _determine_age_rating_and_compliance(self, safety_analysis: Dict) -> Dict[str, Any]:
        """Determine final age rating and platform compliance."""
        # Determine age rating based on content
        if safety_analysis.get('adult_content_detected') or safety_analysis.get('sexual_content_detected'):
            safety_analysis['age_rating'] = 'R'
            safety_analysis['is_safe'] = False
        elif (safety_analysis.get('violence_level') in ['intense', 'graphic'] or 
              safety_analysis.get('language_appropriateness') == 'strong'):
            safety_analysis['age_rating'] = 'PG-13'
        elif (safety_analysis.get('violence_level') == 'moderate' or 
              safety_analysis.get('language_appropriateness') == 'moderate'):
            safety_analysis['age_rating'] = 'PG'
        else:
            safety_analysis['age_rating'] = 'G'
        
        # Platform compliance based on age rating
        age_rating = safety_analysis.get('age_rating', 'G')
        platform_compliance = {
            'youtube': age_rating in ['G', 'PG', 'PG-13'],
            'instagram': age_rating in ['G', 'PG'],
            'tiktok': age_rating in ['G', 'PG']
        }
        
        # Additional restrictions for 18+ content
        if safety_analysis.get('adult_content_detected'):
            platform_compliance = {'youtube': False, 'instagram': False, 'tiktok': False}
            safety_analysis['is_safe'] = False
        
        safety_analysis['platform_compliance'] = platform_compliance
        
        return safety_analysis
    
    async def _analyze_popularity_potential(self, clip: Clip) -> Dict[str, Any]:
        """Analyze the viral/popularity potential of a clip."""
        popularity_analysis = {
            'viral_potential': 0,
            'engagement_factors': [],
            'trend_alignment': 0,
            'shareability_score': 0,
            'hook_strength': 0
        }
        
        try:
            if self.claude_service.is_enabled():
                # AI analysis for popularity potential
                subtitle_text = self._extract_clip_subtitle_text(clip)
                
                popularity_prompt = f"""Analyze the viral potential of this video clip:

Movie: {clip.movie.title} ({clip.movie.year if clip.movie.year else 'Unknown'})
Duration: {clip.duration} seconds
Scene: {clip.scene_description or 'Not provided'}
Dialogue: {subtitle_text or 'No dialogue'}

Rate the following factors (0-10):
1. Hook potential (attention-grabbing opening)
2. Emotional impact (triggers strong emotions)
3. Quotability (memorable lines or moments)
4. Visual appeal (interesting cinematography)
5. Relatability (audience can connect with content)
6. Shareability (likely to be shared on social media)
7. Nostalgia factor (appeals to fond memories)
8. Educational value (teaches something interesting)
9. Entertainment value (pure fun factor)
10. Uniqueness (stands out from other content)

Provide JSON response:
{{
  "viral_score": 0-100,
  "hook_strength": 0-10,
  "emotional_impact": 0-10,
  "shareability": 0-10,
  "engagement_factors": ["factor1", "factor2"],
  "target_demographics": ["demographic1", "demographic2"],
  "best_platforms": ["platform1", "platform2"],
  "trending_potential": "low|medium|high",
  "content_type": "educational|entertainment|inspirational|nostalgic|dramatic",
  "recommendations": ["suggestion1", "suggestion2"]
}}"""
                
                ai_response = await self.claude_service._query_claude(popularity_prompt)
                
                # Parse AI response
                import re
                json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
                if json_match:
                    ai_results = json.loads(json_match.group())
                    popularity_analysis.update({
                        'viral_potential': ai_results.get('viral_score', 0),
                        'hook_strength': ai_results.get('hook_strength', 0),
                        'shareability_score': ai_results.get('shareability', 0),
                        'engagement_factors': ai_results.get('engagement_factors', []),
                        'target_demographics': ai_results.get('target_demographics', []),
                        'best_platforms': ai_results.get('best_platforms', []),
                        'trending_potential': ai_results.get('trending_potential', 'low'),
                        'ai_recommendations': ai_results.get('recommendations', [])
                    })
            
            return popularity_analysis
            
        except Exception as e:
            print(f"Error analyzing popularity potential: {e}")
            return popularity_analysis
    
    def _generate_content_recommendations(self, fame_analysis: Dict, 
                                        safety_analysis: Dict, 
                                        popularity_analysis: Dict) -> Dict[str, Any]:
        """Generate recommendations based on all analyses."""
        recommendations = {
            'should_process': False,
            'priority_level': 'low',
            'suggested_platforms': [],
            'content_optimization': [],
            'safety_actions': [],
            'marketing_suggestions': []
        }
        
        # Safety-first approach
        if not safety_analysis.get('is_safe', True):
            recommendations['should_process'] = False
            recommendations['safety_actions'] = [
                'Content flagged as inappropriate',
                'Manual review required before processing',
                'Consider editing to remove problematic content'
            ]
            return recommendations
        
        # High-value content (famous + safe)
        if fame_analysis.get('is_famous_scene') and safety_analysis.get('is_safe'):
            recommendations['should_process'] = True
            recommendations['priority_level'] = 'high'
            recommendations['marketing_suggestions'].extend([
                'Emphasize iconic nature in title',
                'Use nostalgia marketing approach',
                'Target classic movie enthusiasts'
            ])
        
        # High viral potential + safe
        if popularity_analysis.get('viral_potential', 0) > 70 and safety_analysis.get('is_safe'):
            recommendations['should_process'] = True
            recommendations['priority_level'] = 'high'
            
        # Platform recommendations based on compliance
        for platform, compliant in safety_analysis.get('platform_compliance', {}).items():
            if compliant:
                recommendations['suggested_platforms'].append(platform)
        
        return recommendations
    
    def _calculate_overall_approval(self, fame_analysis: Dict, 
                                  safety_analysis: Dict, 
                                  popularity_analysis: Dict) -> Tuple[float, bool]:
        """Calculate overall score and approval status."""
        # Safety is paramount - reject if not safe
        if not safety_analysis.get('is_safe', True):
            return 0.0, False
        
        # Calculate weighted score
        safety_weight = 0.5
        fame_weight = 0.3
        popularity_weight = 0.2
        
        safety_score = safety_analysis.get('safety_score', 0)
        fame_score = fame_analysis.get('fame_score', 0) / 100  # Normalize to 0-1
        popularity_score = popularity_analysis.get('viral_potential', 0) / 100  # Normalize to 0-1
        
        overall_score = (
            safety_score * safety_weight +
            fame_score * fame_weight +
            popularity_score * popularity_weight
        )
        
        # Approve if score > 0.6 and safe
        approved = overall_score > 0.6 and safety_analysis.get('is_safe', True)
        
        return overall_score, approved
    
    def _extract_clip_subtitle_text(self, clip: Clip) -> Optional[str]:
        """Extract subtitle text for a specific clip."""
        try:
            if not clip.movie.subtitle_path or not os.path.exists(clip.movie.subtitle_path):
                return None
            
            import pysubs2
            subs = pysubs2.load(clip.movie.subtitle_path)
            
            start_ms = int(clip.start_time * 1000)
            end_ms = int((clip.start_time + clip.duration) * 1000)
            
            clip_text = []
            for line in subs:
                if line.start < end_ms and line.end > start_ms:
                    clean_text = line.text.replace('\\N', ' ').strip()
                    if clean_text:
                        clip_text.append(clean_text)
            
            return ' '.join(clip_text) if clip_text else None
            
        except Exception as e:
            print(f"Error extracting subtitle text: {e}")
            return None
    
    def _score_to_violence_level(self, score: float) -> str:
        """Convert violence score to level."""
        if score < 0.2:
            return 'none'
        elif score < 0.4:
            return 'mild'
        elif score < 0.6:
            return 'moderate'
        elif score < 0.8:
            return 'intense'
        else:
            return 'graphic'
    
    def _score_to_language_level(self, score: float) -> str:
        """Convert language score to level."""
        if score < 0.2:
            return 'clean'
        elif score < 0.4:
            return 'mild'
        elif score < 0.6:
            return 'moderate'
        else:
            return 'strong'
    
    async def _ai_analyze_scene_fame(self, clip: Clip) -> Dict[str, Any]:
        """Use AI to analyze if scene is famous/iconic."""
        subtitle_text = self._extract_clip_subtitle_text(clip)
        
        fame_prompt = f"""Analyze if this movie clip contains famous or iconic scenes:

Movie: {clip.movie.title} ({clip.movie.year if clip.movie.year else 'Unknown'})
Scene Description: {clip.scene_description or 'Not provided'}
Dialogue: {subtitle_text or 'No dialogue available'}

Consider:
1. Is this a widely quoted or referenced scene?
2. Does it contain iconic dialogue or memorable quotes?
3. Is this scene culturally significant or historically important?
4. Has this scene been parodied or referenced in other media?
5. Is this scene representative of the film's most famous moments?

Provide JSON response:
{{
  "is_iconic": true/false,
  "fame_level": "unknown|low|moderate|high|legendary",
  "cultural_significance": "none|local|national|international",
  "quote_quality": 0-10,
  "memorability": 0-10,
  "reference_potential": 0-10,
  "historical_importance": 0-10,
  "reasoning": "Explanation of fame assessment"
}}"""
        
        try:
            ai_response = await self.claude_service._query_claude(fame_prompt)
            
            import re
            json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
            if json_match:
                ai_results = json.loads(json_match.group())
                
                # Convert to our format
                fame_level_scores = {
                    'unknown': 0, 'low': 20, 'moderate': 40, 
                    'high': 70, 'legendary': 95
                }
                
                return {
                    'ai_is_famous': ai_results.get('is_iconic', False),
                    'ai_fame_score': fame_level_scores.get(ai_results.get('fame_level', 'unknown'), 0),
                    'cultural_significance': ai_results.get('cultural_significance', 'none'),
                    'memorability': ai_results.get('memorability', 0),
                    'ai_reasoning': ai_results.get('reasoning', '')
                }
        
        except Exception as e:
            print(f"Error in AI fame analysis: {e}")
        
        return {}
    
    def get_popular_clips_recommendations(self, limit: int = 10) -> List[Dict]:
        """Get recommendations for the most popular/famous clips to process."""
        try:
            # Query clips with analysis data
            clips = self.db.query(Clip).filter(
                Clip.quality_score > 60
            ).limit(limit * 3).all()  # Get more to filter
            
            recommendations = []
            
            for clip in clips:
                # Run quick popularity assessment
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                
                try:
                    analysis = loop.run_until_complete(
                        self.analyze_clip_popularity_and_safety(clip)
                    )
                    
                    if analysis.get('approved_for_upload'):
                        recommendations.append({
                            'clip_id': clip.id,
                            'movie_title': clip.movie.title,
                            'fame_score': analysis.get('fame_analysis', {}).get('fame_score', 0),
                            'viral_potential': analysis.get('popularity_analysis', {}).get('viral_potential', 0),
                            'safety_score': analysis.get('safety_analysis', {}).get('safety_score', 0),
                            'overall_score': analysis.get('overall_score', 0),
                            'is_famous': analysis.get('fame_analysis', {}).get('is_famous_scene', False),
                            'recommended_platforms': analysis.get('recommendations', {}).get('suggested_platforms', [])
                        })
                
                finally:
                    loop.close()
            
            # Sort by overall score and return top recommendations
            recommendations.sort(key=lambda x: x['overall_score'], reverse=True)
            return recommendations[:limit]
            
        except Exception as e:
            print(f"Error getting popular clips recommendations: {e}")
            return []
    
    def close(self):
        """Close the database session."""
        if self.db:
            self.db.close()
