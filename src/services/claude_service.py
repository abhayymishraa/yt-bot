"""
Claude AI service for intelligent video analysis and content generation.
"""
import asyncio
from typing import Dict, List, Optional, Tuple, Any
import json
import logging
from datetime import datetime

from src.core.config import settings

logger = logging.getLogger(__name__)


class ClaudeService:
    """Service for Claude AI integration in video analysis and content generation."""
    
    def __init__(self):
        self.client = None
        self.enabled = settings.ENABLE_AI_ANALYSIS and settings.CLAUDE_API_KEY
        
        if self.enabled:
            try:
                import anthropic
                self.client = anthropic.Anthropic(
                    api_key=settings.CLAUDE_API_KEY,
                    timeout=settings.AI_ANALYSIS_TIMEOUT
                )
                logger.info("Claude AI service initialized successfully")
            except ImportError:
                logger.error("Anthropic package not installed. Install with: pip install anthropic")
                self.enabled = False
            except Exception as e:
                logger.error(f"Failed to initialize Claude AI: {e}")
                self.enabled = False
        else:
            logger.info("Claude AI service disabled (no API key or disabled in config)")
    
    async def analyze_video_content(self, 
                                   subtitle_text: Optional[str] = None,
                                   scene_description: Optional[str] = None,
                                   duration: float = 0,
                                   movie_title: str = "",
                                   movie_year: Optional[int] = None) -> Dict[str, Any]:
        """
        Comprehensive video content analysis using Claude.
        
        Args:
            subtitle_text: Text content from subtitles
            scene_description: Basic scene description
            duration: Clip duration in seconds
            movie_title: Title of source movie
            movie_year: Year of source movie
            
        Returns:
            Dictionary with analysis results
        """
        if not self.enabled:
            return self._get_fallback_analysis()
        
        try:
            # Construct analysis prompt
            prompt = self._build_content_analysis_prompt(
                subtitle_text, scene_description, duration, movie_title, movie_year
            )
            
            # Get Claude analysis
            response = await self._query_claude(prompt)
            
            # Parse structured response
            analysis = self._parse_content_analysis(response)
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error in video content analysis: {e}")
            return self._get_fallback_analysis()
    
    async def generate_video_metadata(self, 
                                     content_analysis: Dict[str, Any],
                                     target_category: str = "general",
                                     platform: str = "youtube") -> Dict[str, Any]:
        """
        Generate optimized video metadata using Claude.
        
        Args:
            content_analysis: Results from analyze_video_content
            target_category: Target content category
            platform: Target platform (youtube, instagram, tiktok)
            
        Returns:
            Dictionary with generated metadata
        """
        if not self.enabled:
            return self._get_fallback_metadata(target_category)
        
        try:
            # Build metadata generation prompt
            prompt = self._build_metadata_generation_prompt(
                content_analysis, target_category, platform
            )
            
            # Get Claude generation
            response = await self._query_claude(prompt)
            
            # Parse metadata response
            metadata = self._parse_metadata_response(response)
            
            return metadata
            
        except Exception as e:
            logger.error(f"Error generating video metadata: {e}")
            return self._get_fallback_metadata(target_category)
    
    async def suggest_category(self, 
                             subtitle_text: Optional[str] = None,
                             scene_description: Optional[str] = None,
                             movie_title: str = "",
                             movie_year: Optional[int] = None) -> Dict[str, Any]:
        """
        AI-powered content categorization.
        
        Returns:
            Dictionary with suggested category and confidence
        """
        if not self.enabled:
            return {"category": "general", "confidence": 0.5, "reasoning": "AI disabled"}
        
        try:
            prompt = self._build_categorization_prompt(
                subtitle_text, scene_description, movie_title, movie_year
            )
            
            response = await self._query_claude(prompt)
            result = self._parse_categorization_response(response)
            
            return result
            
        except Exception as e:
            logger.error(f"Error in category suggestion: {e}")
            return {"category": "general", "confidence": 0.0, "reasoning": f"Error: {e}"}
    
    async def assess_content_quality(self,
                                   content_analysis: Dict[str, Any],
                                   target_category: str = "general") -> Dict[str, Any]:
        """
        AI-powered content quality assessment.
        
        Returns:
            Dictionary with quality score and recommendations
        """
        if not self.enabled:
            return {"quality_score": 70, "assessment": "Default scoring", "suggestions": []}
        
        try:
            prompt = self._build_quality_assessment_prompt(content_analysis, target_category)
            response = await self._query_claude(prompt)
            assessment = self._parse_quality_assessment(response)
            
            return assessment
            
        except Exception as e:
            logger.error(f"Error in quality assessment: {e}")
            return {"quality_score": 50, "assessment": f"Error: {e}", "suggestions": []}
    
    async def check_content_appropriateness(self,
                                          subtitle_text: Optional[str] = None,
                                          scene_description: Optional[str] = None,
                                          target_category: str = "general") -> Dict[str, Any]:
        """
        Check content appropriateness for target category and platform.
        
        Returns:
            Dictionary with appropriateness assessment
        """
        if not self.enabled:
            return {"appropriate": True, "confidence": 0.5, "issues": [], "recommendations": []}
        
        try:
            prompt = self._build_appropriateness_prompt(
                subtitle_text, scene_description, target_category
            )
            
            response = await self._query_claude(prompt)
            assessment = self._parse_appropriateness_response(response)
            
            return assessment
            
        except Exception as e:
            logger.error(f"Error checking content appropriateness: {e}")
            return {"appropriate": False, "confidence": 0.0, "issues": [f"Error: {e}"]}
    
    async def optimize_content_strategy(self,
                                      video_performance_data: List[Dict],
                                      target_metrics: Dict[str, float]) -> Dict[str, Any]:
        """
        AI-powered content strategy optimization based on performance data.
        
        Args:
            video_performance_data: List of video performance metrics
            target_metrics: Target performance goals
            
        Returns:
            Dictionary with optimization recommendations
        """
        if not self.enabled:
            return {"recommendations": ["AI analysis not available"], "confidence": 0.0}
        
        try:
            prompt = self._build_optimization_prompt(video_performance_data, target_metrics)
            response = await self._query_claude(prompt)
            optimization = self._parse_optimization_response(response)
            
            return optimization
            
        except Exception as e:
            logger.error(f"Error in content optimization: {e}")
            return {"recommendations": [f"Error: {e}"], "confidence": 0.0}
    
    async def _query_claude(self, prompt: str) -> str:
        """Query Claude API with the given prompt."""
        try:
            message = await asyncio.to_thread(
                self.client.messages.create,
                model=settings.CLAUDE_MODEL,
                max_tokens=settings.CLAUDE_MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}]
            )
            
            return message.content[0].text
            
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            raise
    
    def _build_content_analysis_prompt(self, subtitle_text, scene_description, duration, movie_title, movie_year):
        """Build prompt for content analysis."""
        prompt = f"""Analyze this video clip content for YouTube Shorts optimization:

Movie: {movie_title} ({movie_year if movie_year else 'Unknown'})
Duration: {duration} seconds
Scene Description: {scene_description or 'Not provided'}
Subtitle Text: {subtitle_text or 'No subtitles available'}

Please provide analysis in JSON format with these fields:
- emotional_tone: (string) Overall emotional tone of the content
- themes: (array) Main themes or topics covered
- engagement_potential: (number 1-10) How engaging this content is likely to be
- target_audience: (string) Primary target audience
- key_moments: (array) Most interesting or engaging moments
- content_type: (string) Type of content (dialogue, action, emotional, educational, etc.)
- visual_elements: (string) Description of likely visual elements
- pacing: (string) Content pacing (fast, medium, slow)
- memorable_quotes: (array) Any particularly memorable or quotable lines
- hook_potential: (number 1-10) How good this is as a hook for short-form content

Focus on what would make this compelling for short-form video platforms."""
        
        return prompt
    
    def _build_metadata_generation_prompt(self, content_analysis, target_category, platform):
        """Build prompt for metadata generation."""
        prompt = f"""Generate optimized metadata for a {platform} video based on this analysis:

Content Analysis: {json.dumps(content_analysis, indent=2)}
Target Category: {target_category}
Platform: {platform}

Generate metadata in JSON format:
- title: Engaging title optimized for {platform} (under 100 characters)
- description: Compelling description that encourages engagement
- tags: Array of relevant hashtags/tags (10-15 items)
- thumbnail_text: Text suggestions for thumbnail overlay
- hook_suggestions: Array of potential opening hooks
- cta_suggestions: Array of call-to-action suggestions
- best_posting_times: Suggested optimal posting times
- audience_targeting: Suggested audience demographics

Optimize for maximum engagement and discoverability on {platform}."""
        
        return prompt
    
    def _build_categorization_prompt(self, subtitle_text, scene_description, movie_title, movie_year):
        """Build prompt for content categorization."""
        available_categories = ["children", "men", "motivation", "action", "romance", "general"]
        
        prompt = f"""Categorize this video content into one of these categories:
{', '.join(available_categories)}

Content Details:
Movie: {movie_title} ({movie_year if movie_year else 'Unknown'})
Scene: {scene_description or 'Not provided'}
Dialogue: {subtitle_text or 'No dialogue'}

Provide response in JSON format:
- category: (string) Best fitting category from the list above
- confidence: (number 0-1) Confidence in this categorization
- reasoning: (string) Brief explanation of why this category fits
- secondary_category: (string) Second-best category option
- category_scores: (object) Scores for each category (0-1)

Consider the content type, target audience, emotional tone, and themes when categorizing."""
        
        return prompt
    
    def _build_quality_assessment_prompt(self, content_analysis, target_category):
        """Build prompt for quality assessment."""
        prompt = f"""Assess the quality of this video content for short-form platforms:

Content Analysis: {json.dumps(content_analysis, indent=2)}
Target Category: {target_category}

Evaluate and provide response in JSON format:
- quality_score: (number 1-100) Overall content quality score
- strengths: (array) Key strengths of this content
- weaknesses: (array) Areas that could be improved
- engagement_factors: (array) Elements that drive engagement
- improvement_suggestions: (array) Specific recommendations for enhancement
- platform_suitability: (object) Suitability scores for different platforms
- viral_potential: (number 1-10) Potential for viral spread
- retention_score: (number 1-10) Likely viewer retention rate

Consider factors like storytelling, emotional impact, visual appeal, pacing, and audience appeal."""
        
        return prompt
    
    def _build_appropriateness_prompt(self, subtitle_text, scene_description, target_category):
        """Build prompt for content appropriateness check."""
        prompt = f"""Check if this content is appropriate for the target category and platform guidelines:

Target Category: {target_category}
Scene Description: {scene_description or 'Not provided'}
Dialogue: {subtitle_text or 'No dialogue'}

Evaluate for:
- Platform policy compliance (YouTube, Instagram, TikTok)
- Age-appropriateness for target category
- Content guidelines adherence
- Cultural sensitivity
- Commercial viability

Provide response in JSON format:
- appropriate: (boolean) Whether content is appropriate
- confidence: (number 0-1) Confidence in this assessment
- platform_compliance: (object) Compliance scores for each platform
- age_rating: (string) Suggested age rating
- content_warnings: (array) Any content warnings needed
- issues: (array) Specific issues identified
- recommendations: (array) Suggestions to address any issues
- risk_level: (string) Overall risk level (low, medium, high)"""
        
        return prompt
    
    def _build_optimization_prompt(self, performance_data, target_metrics):
        """Build prompt for content optimization."""
        prompt = f"""Analyze video performance data and provide optimization recommendations:

Performance Data: {json.dumps(performance_data[:10], indent=2)}  # Limit data size
Target Metrics: {json.dumps(target_metrics, indent=2)}

Provide analysis in JSON format:
- performance_summary: (string) Overview of current performance
- top_performing_patterns: (array) Patterns in high-performing content
- underperforming_areas: (array) Areas that need improvement
- content_recommendations: (array) Specific content strategy suggestions
- timing_recommendations: (array) Optimal posting time suggestions
- format_recommendations: (array) Video format and style suggestions
- audience_insights: (object) Insights about audience preferences
- optimization_priority: (array) Prioritized list of improvements to make
- predicted_improvements: (object) Expected impact of recommendations
- confidence: (number 0-1) Confidence in these recommendations

Focus on actionable insights that can improve engagement, reach, and conversion rates."""
        
        return prompt
    
    def _parse_content_analysis(self, response: str) -> Dict[str, Any]:
        """Parse Claude response for content analysis."""
        try:
            # Try to extract JSON from response
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        # Fallback parsing
        return {
            "emotional_tone": "neutral",
            "themes": ["general"],
            "engagement_potential": 5,
            "target_audience": "general",
            "key_moments": [],
            "content_type": "dialogue",
            "pacing": "medium",
            "hook_potential": 5,
            "analysis_source": "fallback_parsing"
        }
    
    def _parse_metadata_response(self, response: str) -> Dict[str, Any]:
        """Parse Claude response for metadata generation."""
        try:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        return {
            "title": "Interesting Movie Moment",
            "description": "Amazing scene from a classic film",
            "tags": ["movies", "classic", "entertainment"],
            "thumbnail_text": "AMAZING",
            "hook_suggestions": ["You won't believe what happens next"],
            "metadata_source": "fallback"
        }
    
    def _parse_categorization_response(self, response: str) -> Dict[str, Any]:
        """Parse Claude response for categorization."""
        try:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        return {
            "category": "general",
            "confidence": 0.5,
            "reasoning": "Fallback categorization",
            "secondary_category": "action"
        }
    
    def _parse_quality_assessment(self, response: str) -> Dict[str, Any]:
        """Parse Claude response for quality assessment."""
        try:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        return {
            "quality_score": 70,
            "strengths": ["Engaging content"],
            "weaknesses": ["Could be improved"],
            "improvement_suggestions": ["Consider better pacing"],
            "viral_potential": 5
        }
    
    def _parse_appropriateness_response(self, response: str) -> Dict[str, Any]:
        """Parse Claude response for appropriateness check."""
        try:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        return {
            "appropriate": True,
            "confidence": 0.8,
            "issues": [],
            "risk_level": "low"
        }
    
    def _parse_optimization_response(self, response: str) -> Dict[str, Any]:
        """Parse Claude response for optimization recommendations."""
        try:
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        return {
            "recommendations": ["Improve content quality", "Better timing"],
            "confidence": 0.6,
            "optimization_priority": ["content", "timing"]
        }
    
    def _get_fallback_analysis(self) -> Dict[str, Any]:
        """Get fallback analysis when AI is not available."""
        return {
            "emotional_tone": "neutral",
            "themes": ["general"],
            "engagement_potential": 5,
            "target_audience": "general",
            "content_type": "general",
            "pacing": "medium",
            "hook_potential": 5,
            "analysis_source": "fallback",
            "ai_enabled": False
        }
    
    def _get_fallback_metadata(self, category: str) -> Dict[str, Any]:
        """Get fallback metadata when AI is not available."""
        return {
            "title": f"Amazing {category.title()} Movie Moment",
            "description": f"Great {category} scene from a classic film. Like and subscribe for more!",
            "tags": [f"#{category}", "#movies", "#classic", "#entertainment"],
            "metadata_source": "fallback",
            "ai_enabled": False
        }
    
    def is_enabled(self) -> bool:
        """Check if Claude AI service is enabled and configured."""
        return self.enabled
    
    def get_status(self) -> Dict[str, Any]:
        """Get current service status."""
        return {
            "enabled": self.enabled,
            "api_key_configured": bool(settings.CLAUDE_API_KEY),
            "model": settings.CLAUDE_MODEL if self.enabled else None,
            "max_tokens": settings.CLAUDE_MAX_TOKENS if self.enabled else None,
            "timeout": settings.AI_ANALYSIS_TIMEOUT if self.enabled else None
        }
    
    async def analyze_scene_content(self, prompt: str) -> dict:
        """
        Analyze scene content using AI for autonomous processing.
        
        Args:
            prompt: The scene analysis prompt
            
        Returns:
            Dict containing scene analysis results
        """
        try:
            logger.info("🤖 Analyzing scene content with AI")
            
            if not self.enabled:
                return {
                    "famous_score": 50,
                    "viral_potential": 50,
                    "description": "AI analysis not available",
                    "worth_making": True,
                    "target_audience": "general",
                    "reasoning": "AI service disabled",
                    "suggested_title": "Classic Movie Scene",
                    "hashtags": ["classic", "movie"]
                }
            
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=2000,
                system="""You are an expert film analyst and viral content creator. 
                You analyze movie scenes to determine their viral potential and memorability.
                Always respond with valid JSON format as requested.""",
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )
            
            content = response.content[0].text.strip()
            
            # Parse JSON response
            try:
                analysis = json.loads(content)
                return analysis
            except json.JSONDecodeError:
                # Try to extract JSON from the response
                import re
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    analysis = json.loads(json_match.group())
                    return analysis
                else:
                    # Return default analysis if JSON parsing fails
                    return {
                        "famous_score": 50,
                        "viral_potential": 50,
                        "description": "Scene analysis unavailable",
                        "worth_making": False,
                        "target_audience": "general",
                        "reasoning": "Could not parse AI response",
                        "suggested_title": "Classic Movie Scene",
                        "hashtags": ["classic", "movie"]
                    }
                    
        except Exception as e:
            logger.error(f"Error in scene content analysis: {e}")
            return {
                "famous_score": 0,
                "viral_potential": 0,
                "description": f"Analysis failed: {e}",
                "worth_making": False,
                "target_audience": "general",
                "reasoning": "AI analysis error",
                "suggested_title": "Classic Movie Scene",
                "hashtags": ["classic", "movie"]
            }
