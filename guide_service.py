import hashlib
import difflib
from datetime import datetime
from typing import List, Optional, Dict, Any
from collections import defaultdict

from models import (
    db, Guide, TourGroup, GuideAchievement, User, TravelAgency
)


class GuideService:
    @staticmethod
    def get_guide_by_id(guide_id: int) -> Optional[Guide]:
        return Guide.query.get(guide_id)
    
    @staticmethod
    def get_guide_by_user_id(user_id: int) -> Optional[Guide]:
        return Guide.query.filter_by(user_id=user_id).first()
    
    @staticmethod
    def get_guide_by_no(guide_no: str) -> Optional[Guide]:
        return Guide.query.filter_by(guide_no=guide_no).first()
    
    @staticmethod
    def get_all_guides(status: Optional[str] = None) -> List[Guide]:
        query = Guide.query
        if status:
            query = query.filter_by(status=status)
        return query.all()
    
    @staticmethod
    def create_guide(
        user_id: int,
        license_no: Optional[str] = None,
        level: str = 'junior',
        specialization: Optional[str] = None,
        languages: Optional[str] = None,
    ) -> Guide:
        import uuid
        
        existing_guide = Guide.query.filter_by(user_id=user_id).first()
        if existing_guide:
            raise ValueError('该用户已注册为导游')
        
        user = User.query.get(user_id)
        if not user:
            raise ValueError('用户不存在')
        
        guide_no = f'GD{datetime.now().strftime("%Y%m%d")}{uuid.uuid4().hex[:6].upper()}'
        
        guide = Guide(
            user_id=user_id,
            guide_no=guide_no,
            license_no=license_no,
            level=level,
            specialization=specialization,
            languages=languages,
            rating=5.0,
            total_groups=0,
            total_reviews=0,
            status='active',
        )
        db.session.add(guide)
        db.session.commit()
        
        return guide
    
    @staticmethod
    def update_guide_rating(guide_id: int, new_rating: float) -> Guide:
        guide = Guide.query.get(guide_id)
        if not guide:
            raise ValueError('导游不存在')
        
        guide.total_reviews += 1
        guide.rating = round(
            (guide.rating * (guide.total_reviews - 1) + new_rating) / guide.total_reviews,
            2
        )
        db.session.commit()
        
        return guide


class PlagiarismChecker:
    @staticmethod
    def generate_content_hash(content: str) -> str:
        if not content:
            content = ''
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    @staticmethod
    def calculate_similarity(text1: str, text2: str) -> float:
        if not text1 or not text2:
            return 0.0
        
        return difflib.SequenceMatcher(None, text1, text2).ratio()
    
    @staticmethod
    def check_exact_duplicate(
        content_hash: str,
        exclude_achievement_id: Optional[int] = None,
    ) -> Optional[GuideAchievement]:
        query = GuideAchievement.query.filter_by(
            content_hash=content_hash,
            is_duplicate=False,
        )
        if exclude_achievement_id:
            query = query.filter(GuideAchievement.id != exclude_achievement_id)
        
        return query.first()
    
    @staticmethod
    def find_similar_achievements(
        content: str,
        threshold: float = 0.85,
        exclude_achievement_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        query = GuideAchievement.query.filter(
            GuideAchievement.audit_status != 'rejected',
            GuideAchievement.is_duplicate == False,
        )
        if exclude_achievement_id:
            query = query.filter(GuideAchievement.id != exclude_achievement_id)
        
        achievements = query.all()
        similar_ones = []
        
        for ach in achievements:
            if ach.content:
                similarity = PlagiarismChecker.calculate_similarity(content, ach.content)
                if similarity >= threshold:
                    similar_ones.append({
                        'achievement_id': ach.id,
                        'guide_id': ach.guide_id,
                        'title': ach.title,
                        'similarity': round(similarity, 4),
                        'audit_status': ach.audit_status,
                    })
        
        return sorted(similar_ones, key=lambda x: x['similarity'], reverse=True)


class GuideAchievementService:
    @staticmethod
    def get_achievement_by_id(achievement_id: int) -> Optional[GuideAchievement]:
        return GuideAchievement.query.get(achievement_id)
    
    @staticmethod
    def get_guide_achievements(
        guide_id: int,
        audit_status: Optional[str] = None,
    ) -> List[GuideAchievement]:
        query = GuideAchievement.query.filter_by(guide_id=guide_id)
        if audit_status:
            query = query.filter_by(audit_status=audit_status)
        return query.order_by(GuideAchievement.created_at.desc()).all()
    
    @staticmethod
    def get_pending_audits() -> List[GuideAchievement]:
        return GuideAchievement.query.filter_by(
            audit_status='submitted'
        ).order_by(GuideAchievement.created_at).all()
    
    @staticmethod
    def create_draft(
        guide_id: int,
        achievement_type: str,
        title: str,
        content: str,
        tour_group_id: Optional[int] = None,
        review_count: int = 0,
        average_rating: float = 5.0,
    ) -> GuideAchievement:
        guide = Guide.query.get(guide_id)
        if not guide or guide.status != 'active':
            raise ValueError('导游不存在或状态无效')
        
        content_hash = PlagiarismChecker.generate_content_hash(content)
        
        achievement = GuideAchievement(
            guide_id=guide_id,
            tour_group_id=tour_group_id,
            achievement_type=achievement_type,
            title=title,
            content=content,
            review_count=review_count,
            average_rating=average_rating,
            content_hash=content_hash,
            is_duplicate=False,
            audit_status='draft',
        )
        db.session.add(achievement)
        db.session.commit()
        
        return achievement
    
    @staticmethod
    def submit_for_audit(achievement_id: int) -> Dict[str, Any]:
        achievement = GuideAchievement.query.get(achievement_id)
        if not achievement:
            return {'success': False, 'reason': '成果不存在'}
        
        if achievement.audit_status != 'draft':
            return {'success': False, 'reason': '只有草稿可以提交审核'}
        
        exact_duplicate = PlagiarismChecker.check_exact_duplicate(
            achievement.content_hash,
            exclude_achievement_id=achievement.id,
        )
        
        similar_achievements = PlagiarismChecker.find_similar_achievements(
            achievement.content,
            threshold=0.85,
            exclude_achievement_id=achievement.id,
        )
        
        is_duplicate = exact_duplicate is not None
        if is_duplicate:
            achievement.is_duplicate = True
            achievement.duplicate_of_id = exact_duplicate.id
        
        achievement.audit_status = 'submitted'
        db.session.commit()
        
        return {
            'success': True,
            'achievement_id': achievement.id,
            'is_duplicate': is_duplicate,
            'exact_duplicate_of': exact_duplicate.id if exact_duplicate else None,
            'similar_count': len(similar_achievements),
            'similar_achievements': similar_achievements[:5],
        }
    
    @staticmethod
    def audit_achievement(
        achievement_id: int,
        auditor_id: int,
        approved: bool,
        comment: Optional[str] = None,
    ) -> Dict[str, Any]:
        achievement = GuideAchievement.query.get(achievement_id)
        if not achievement:
            return {'success': False, 'reason': '成果不存在'}
        
        if achievement.audit_status != 'submitted':
            return {'success': False, 'reason': '只有待审核的成果可以审核'}
        
        auditor = User.query.get(auditor_id)
        if not auditor or auditor.user_type not in ['manager', 'admin']:
            return {'success': False, 'reason': '没有审核权限'}
        
        achievement.audit_status = 'approved' if approved else 'rejected'
        achievement.auditor_id = auditor_id
        achievement.audit_comment = comment
        achievement.audit_time = datetime.utcnow()
        
        if approved and achievement.average_rating > 0:
            guide = Guide.query.get(achievement.guide_id)
            if guide:
                if achievement.review_count > 0:
                    for _ in range(achievement.review_count):
                        guide.total_reviews += 1
                        guide.rating = round(
                            (guide.rating * (guide.total_reviews - 1) + achievement.average_rating) / guide.total_reviews,
                            2
                        )
        
        db.session.commit()
        
        return {
            'success': True,
            'achievement_id': achievement.id,
            'audit_status': achievement.audit_status,
            'audit_time': achievement.audit_time.isoformat(),
        }
    
    @staticmethod
    def update_draft(
        achievement_id: int,
        title: Optional[str] = None,
        content: Optional[str] = None,
        review_count: Optional[int] = None,
        average_rating: Optional[float] = None,
    ) -> GuideAchievement:
        achievement = GuideAchievement.query.get(achievement_id)
        if not achievement:
            raise ValueError('成果不存在')
        
        if achievement.audit_status != 'draft':
            raise ValueError('只有草稿可以修改')
        
        if title:
            achievement.title = title
        if content:
            achievement.content = content
            achievement.content_hash = PlagiarismChecker.generate_content_hash(content)
        if review_count is not None:
            achievement.review_count = review_count
        if average_rating is not None:
            achievement.average_rating = average_rating
        
        db.session.commit()
        
        return achievement
    
    @staticmethod
    def get_achievement_statistics(guide_id: int) -> Dict[str, Any]:
        achievements = GuideAchievement.query.filter_by(guide_id=guide_id).all()
        
        stats = {
            'total': len(achievements),
            'by_status': defaultdict(int),
            'by_type': defaultdict(int),
            'total_reviews': 0,
            'average_rating': 0.0,
            'duplicate_count': 0,
        }
        
        approved_ratings = []
        for ach in achievements:
            stats['by_status'][ach.audit_status] += 1
            stats['by_type'][ach.achievement_type] += 1
            stats['total_reviews'] += ach.review_count
            
            if ach.audit_status == 'approved':
                approved_ratings.append(ach.average_rating)
            
            if ach.is_duplicate:
                stats['duplicate_count'] += 1
        
        if approved_ratings:
            stats['average_rating'] = round(sum(approved_ratings) / len(approved_ratings), 2)
        
        return {
            'guide_id': guide_id,
            **stats,
            'by_status': dict(stats['by_status']),
            'by_type': dict(stats['by_type']),
        }


class GuidePerformanceService:
    @staticmethod
    def get_guide_performance(guide_id: int) -> Dict[str, Any]:
        guide = Guide.query.get(guide_id)
        if not guide:
            return {'success': False, 'reason': '导游不存在'}
        
        achievements = GuideAchievement.query.filter_by(
            guide_id=guide_id,
            audit_status='approved',
        ).all()
        
        tour_groups = TourGroup.query.filter_by(
            guide_id=guide_id,
            status='completed',
        ).all()
        
        total_reviews = sum(a.review_count for a in achievements)
        avg_rating = guide.rating
        
        performance_score = 0.0
        if total_reviews > 0:
            performance_score = min(100, avg_rating * 20)
        
        return {
            'success': True,
            'guide_id': guide.id,
            'guide_no': guide.guide_no,
            'level': guide.level,
            'rating': avg_rating,
            'total_groups': guide.total_groups,
            'total_reviews': total_reviews,
            'approved_achievements': len(achievements),
            'completed_tours': len(tour_groups),
            'performance_score': round(performance_score, 2),
        }
    
    @staticmethod
    def get_top_guides(limit: int = 10) -> List[Dict[str, Any]]:
        guides = Guide.query.filter_by(status='active').all()
        
        guide_scores = []
        for guide in guides:
            perf = GuidePerformanceService.get_guide_performance(guide.id)
            if perf['success']:
                guide_scores.append(perf)
        
        return sorted(
            guide_scores,
            key=lambda x: (x['performance_score'], x['rating'], x['total_reviews']),
            reverse=True,
        )[:limit]
