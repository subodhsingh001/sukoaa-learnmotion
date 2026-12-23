"""School academic structure, isolated by authenticated school."""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import get_db
from .models import User, AcademicYear, SchoolSection, SchoolSubject, SectionSubject
from .security import current_user

router = APIRouter(prefix='/school/structure', tags=['School structure'])

def admin(user):
    if user.role != 'admin': raise HTTPException(403, 'School admin required')

def owned(db, model, identifier, school_id):
    obj = db.get(model, identifier)
    if obj is None or obj.school_id != school_id: raise HTTPException(404, 'Record not found')
    return obj

def save(db):
    try: db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Duplicate or invalid record')

class YearInput(BaseModel):
    name: str = Field(min_length=3,max_length=40)
    start_date: datetime
    end_date: datetime

class SectionInput(BaseModel):
    academic_year_id: int
    grade: int = Field(ge=1,le=12)
    section: str = Field(min_length=1,max_length=20)

class SubjectInput(BaseModel):
    name: str = Field(min_length=2,max_length=100)
    code: str = Field(min_length=2,max_length=30)

class AssignmentInput(BaseModel):
    section_id: int
    subject_id: int

@router.get('/years')
def years(user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    return list(db.scalars(select(AcademicYear).where(AcademicYear.school_id==user.school_id).order_by(AcademicYear.start_date.desc())))

@router.post('/years',status_code=201)
def add_year(data:YearInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    if data.end_date <= data.start_date: raise HTTPException(422,'End date must follow start date')
    obj=AcademicYear(school_id=user.school_id,**data.model_dump())
    db.add(obj);save(db);db.refresh(obj);return obj

@router.put('/years/{year_id}/activate')
def activate_year(year_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);obj=owned(db,AcademicYear,year_id,user.school_id)
    db.execute(update(AcademicYear).where(AcademicYear.school_id==user.school_id).values(is_active=False))
    obj.is_active=True;save(db);return {'active_year_id':obj.id}

@router.get('/sections')
def sections(user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    return list(db.scalars(select(SchoolSection).where(SchoolSection.school_id==user.school_id).order_by(SchoolSection.grade,SchoolSection.section)))

@router.post('/sections',status_code=201)
def add_section(data:SectionInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);owned(db,AcademicYear,data.academic_year_id,user.school_id)
    obj=SchoolSection(school_id=user.school_id,academic_year_id=data.academic_year_id,grade=data.grade,section=data.section.strip().upper())
    db.add(obj);save(db);db.refresh(obj);return obj

@router.get('/subjects')
def subjects(user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    return list(db.scalars(select(SchoolSubject).where(SchoolSubject.school_id==user.school_id).order_by(SchoolSubject.name)))

@router.post('/subjects',status_code=201)
def add_subject(data:SubjectInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    obj=SchoolSubject(school_id=user.school_id,name=data.name.strip(),code=data.code.strip().upper())
    db.add(obj);save(db);db.refresh(obj);return obj

@router.get('/assignments')
def assignments(user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    rows=db.execute(select(SectionSubject.section_id,SectionSubject.subject_id).join(SchoolSection,SchoolSection.id==SectionSubject.section_id).where(SchoolSection.school_id==user.school_id))
    return [{'section_id':s,'subject_id':t} for s,t in rows]

@router.post('/assignments',status_code=201)
def add_assignment(data:AssignmentInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);owned(db,SchoolSection,data.section_id,user.school_id);owned(db,SchoolSubject,data.subject_id,user.school_id)
    db.add(SectionSubject(**data.model_dump()));save(db);return {'assigned':True}

@router.delete('/assignments/{section_id}/{subject_id}')
def delete_assignment(section_id:int,subject_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);owned(db,SchoolSection,section_id,user.school_id)
    obj=db.scalar(select(SectionSubject).where(SectionSubject.section_id==section_id,SectionSubject.subject_id==subject_id))
    if obj is None: raise HTTPException(404,'Assignment not found')
    db.delete(obj);save(db);return {'removed':True}

@router.put('/years/{identifier}')
def edit_year(identifier:int,data:YearInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);obj=owned(db,AcademicYear,identifier,user.school_id)
    if data.end_date <= data.start_date: raise HTTPException(422,'End date must follow start date')
    for key,value in data.model_dump().items(): setattr(obj,key,value)
    save(db);return {'updated':True}

@router.put('/sections/{identifier}')
def edit_section(identifier:int,data:SectionInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);obj=owned(db,SchoolSection,identifier,user.school_id)
    owned(db,AcademicYear,data.academic_year_id,user.school_id)
    if not data.section.strip(): raise HTTPException(422,'Section required')
    obj.academic_year_id=data.academic_year_id;obj.grade=data.grade;obj.section=data.section.strip().upper()
    save(db);return {'updated':True}

@router.put('/subjects/{identifier}')
def edit_subject(identifier:int,data:SubjectInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);obj=owned(db,SchoolSubject,identifier,user.school_id)
    if len(data.name.strip())<2 or len(data.code.strip())<2: raise HTTPException(422,'Name and code required')
    obj.name=data.name.strip();obj.code=data.code.strip().upper();save(db);return {'updated':True}

@router.put('/assignments/{section_id}/{subject_id}')
def edit_assignment(section_id:int,subject_id:int,data:AssignmentInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);owned(db,SchoolSection,section_id,user.school_id);owned(db,SchoolSubject,subject_id,user.school_id)
    owned(db,SchoolSection,data.section_id,user.school_id);owned(db,SchoolSubject,data.subject_id,user.school_id)
    obj=db.scalar(select(SectionSubject).where(SectionSubject.section_id==section_id,SectionSubject.subject_id==subject_id))
    if obj is None: raise HTTPException(404,'Assignment not found')
    if (section_id,subject_id)!=(data.section_id,data.subject_id):
        db.delete(obj);db.add(SectionSubject(**data.model_dump()));save(db)
    return {'updated':True}

# Teacher management uses existing login accounts; no duplicate identity table.
from pydantic import EmailStr
from sqlalchemy import ForeignKey, UniqueConstraint, String
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .security import passwords

class TeacherProfile(Base):
    __tablename__ = 'school_teacher_profiles'
    teacher_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey('schools.id'), index=True)
    employee_code: Mapped[str] = mapped_column(String(40))
    __table_args__ = (UniqueConstraint('school_id','employee_code'),)

class TeacherAssignment(Base):
    __tablename__ = 'school_teacher_assignments'
    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey('schools.id'), index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    section_subject_id: Mapped[int] = mapped_column(ForeignKey('section_subjects.id'))
    __table_args__ = (UniqueConstraint('teacher_id','section_subject_id'),)

class TeacherInput(BaseModel):
    full_name: str = Field(min_length=2,max_length=140)
    email: EmailStr
    employee_code: str = Field(min_length=1,max_length=40)
    is_active: bool = True
    password: str | None = Field(default=None,min_length=8,max_length=128)

class TeachingInput(BaseModel):
    teacher_id: int
    section_id: int
    subject_id: int

def teacher(db, identifier, school_id):
    obj=owned(db,User,identifier,school_id)
    if obj.role!='teacher': raise HTTPException(404,'Teacher not found')
    return obj

def teacher_view(db,obj):
    profile=db.get(TeacherProfile,obj.id)
    return dict(id=obj.id,full_name=obj.full_name,email=obj.email,is_active=obj.is_active,employee_code=profile.employee_code if profile else '')

def apply_teacher(db,obj,data):
    if not data.full_name.strip() or not data.employee_code.strip(): raise HTTPException(422,'Name and employee code required')
    obj.full_name=data.full_name.strip();obj.email=str(data.email).lower()
    if obj.is_active != data.is_active or data.password: obj.token_version=(obj.token_version or 0)+1
    obj.is_active=data.is_active
    if data.password: obj.password_hash=passwords.hash(data.password)
    try: db.flush()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'Email already registered')
    profile=db.get(TeacherProfile,obj.id)
    if not profile:
        profile=TeacherProfile(teacher_id=obj.id,school_id=obj.school_id);db.add(profile)
    profile.employee_code=data.employee_code.strip().upper()
    save(db);return teacher_view(db,obj)

@router.get('/teachers')
def list_teachers(user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    return [teacher_view(db,t) for t in db.scalars(select(User).where(User.school_id==user.school_id,User.role=='teacher').order_by(User.full_name))]

@router.post('/teachers',status_code=201)
def create_teacher(data:TeacherInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    if not data.password: raise HTTPException(422,'Initial password required')
    obj=User(school_id=user.school_id,role='teacher',token_version=0,is_active=data.is_active)
    db.add(obj);return apply_teacher(db,obj,data)

@router.put('/teachers/{identifier}')
def edit_teacher(identifier:int,data:TeacherInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);return apply_teacher(db,teacher(db,identifier,user.school_id),data)

def teaching_view(db,obj):
    pair=db.get(SectionSubject,obj.section_subject_id)
    return dict(id=obj.id,teacher_id=obj.teacher_id,section_id=pair.section_id,subject_id=pair.subject_id)

def teaching_pair(db,data,school_id):
    t=teacher(db,data.teacher_id,school_id)
    if not t.is_active: raise HTTPException(422,'Teacher is inactive')
    owned(db,SchoolSection,data.section_id,school_id);owned(db,SchoolSubject,data.subject_id,school_id)
    pair=db.scalar(select(SectionSubject).where(SectionSubject.section_id==data.section_id,SectionSubject.subject_id==data.subject_id))
    if not pair: raise HTTPException(422,'Assign this subject to the section first')
    return pair.id

@router.get('/teaching')
def list_teaching(user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    return [teaching_view(db,t) for t in db.scalars(select(TeacherAssignment).where(TeacherAssignment.school_id==user.school_id).order_by(TeacherAssignment.id))]

@router.post('/teaching',status_code=201)
def create_teaching(data:TeachingInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);pair=teaching_pair(db,data,user.school_id)
    obj=TeacherAssignment(school_id=user.school_id,teacher_id=data.teacher_id,section_subject_id=pair)
    db.add(obj);save(db);return teaching_view(db,obj)

@router.put('/teaching/{identifier}')
def edit_teaching(identifier:int,data:TeachingInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);obj=owned(db,TeacherAssignment,identifier,user.school_id)
    obj.section_subject_id=teaching_pair(db,data,user.school_id);obj.teacher_id=data.teacher_id
    save(db);return teaching_view(db,obj)

@router.delete('/teaching/{identifier}')
def remove_teaching(identifier:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);db.delete(owned(db,TeacherAssignment,identifier,user.school_id));save(db);return {'removed':True}

# Student profiles and academic enrollment, independent of legacy classrooms.
from datetime import date
from sqlalchemy import Date, or_, func

class StudentProfile(Base):
    __tablename__ = 'school_student_profiles'
    student_id: Mapped[int] = mapped_column(ForeignKey('users.id'), primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey('schools.id'), index=True)
    admission_no: Mapped[str] = mapped_column(String(40))
    admission_date: Mapped[date | None] = mapped_column(Date)
    birth_date: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str] = mapped_column(String(30), default='')
    guardian_name: Mapped[str] = mapped_column(String(140), default='')
    guardian_phone: Mapped[str] = mapped_column(String(40), default='')
    guardian_email: Mapped[str] = mapped_column(String(254), default='')
    address: Mapped[str] = mapped_column(String(500), default='')
    __table_args__ = (UniqueConstraint('school_id','admission_no'),)

class StudentEnrollment(Base):
    __tablename__ = 'school_student_enrollments'
    id: Mapped[int] = mapped_column(primary_key=True)
    school_id: Mapped[int] = mapped_column(ForeignKey('schools.id'), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    academic_year_id: Mapped[int] = mapped_column(ForeignKey('academic_years.id'), index=True)
    section_id: Mapped[int] = mapped_column(ForeignKey('school_sections.id'), index=True)
    roll_no: Mapped[str] = mapped_column(String(30))
    __table_args__ = (UniqueConstraint('student_id','academic_year_id'),UniqueConstraint('section_id','roll_no'))

class StudentInput(BaseModel):
    full_name: str = Field(min_length=2,max_length=140)
    email: EmailStr
    password: str | None = Field(default=None,min_length=8,max_length=128)
    is_active: bool = True
    admission_no: str = Field(min_length=1,max_length=40)
    admission_date: date | None = None
    birth_date: date | None = None
    gender: str = Field(default='',max_length=30)
    guardian_name: str = Field(default='',max_length=140)
    guardian_phone: str = Field(default='',max_length=40)
    guardian_email: EmailStr | None = None
    address: str = Field(default='',max_length=500)

class StudentAdmissionInput(StudentInput):
    academic_year_id: int
    section_id: int
    roll_no: str = Field(min_length=1,max_length=30)

class EnrollmentInput(BaseModel):
    student_id: int
    section_id: int
    roll_no: str = Field(min_length=1,max_length=30)

def student_account(db, identifier, school_id):
    obj=owned(db,User,identifier,school_id)
    if obj.role!='student': raise HTTPException(404,'Student not found')
    return obj

PROFILE_FIELDS=('admission_no','admission_date','birth_date','gender','guardian_name','guardian_phone','guardian_email','address')
def student_view(obj,profile):
    return dict(id=obj.id,full_name=obj.full_name,email=obj.email,is_active=obj.is_active,**{k:getattr(profile,k) if profile else None for k in PROFILE_FIELDS})

@router.get('/students')
def list_students(q:str='',page:int=1,status:str='',user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    stmt=select(User,StudentProfile).outerjoin(StudentProfile,StudentProfile.student_id==User.id).where(User.school_id==user.school_id,User.role=='student')
    if q.strip():
        term='%'+q.strip()+'%';stmt=stmt.where(or_(User.full_name.ilike(term),User.email.ilike(term),StudentProfile.admission_no.ilike(term)))
    if status in ('active','inactive'):stmt=stmt.where(User.is_active==(status=='active'))
    total=db.scalar(select(func.count()).select_from(stmt.subquery()))
    items=[student_view(u,p) for u,p in db.execute(stmt.order_by(User.full_name,User.id).offset(max(0,page-1)*15).limit(15))]
    ids=[item['id'] for item in items]
    rows=db.execute(select(StudentEnrollment.student_id,SchoolSection.grade,SchoolSection.section,StudentEnrollment.roll_no).join(AcademicYear,AcademicYear.id==StudentEnrollment.academic_year_id).join(SchoolSection,SchoolSection.id==StudentEnrollment.section_id).where(StudentEnrollment.school_id==user.school_id,AcademicYear.school_id==user.school_id,SchoolSection.school_id==user.school_id,AcademicYear.is_active.is_(True),StudentEnrollment.student_id.in_(ids)))
    current={sid:(f'{grade}{section}',roll) for sid,grade,section,roll in rows}
    for item in items:
        item['section'],item['roll_no']=current.get(item['id'],(None,None))
    return {'total':total,'items':items}

@router.get('/students/{identifier}')
def get_student(identifier:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);obj=student_account(db,identifier,user.school_id)
    return student_view(obj,db.get(StudentProfile,obj.id))

def apply_student(db,obj,data,commit=True):
    if not data.full_name.strip() or not data.admission_no.strip():raise HTTPException(422,'Name and admission number required')
    obj.full_name=data.full_name.strip();obj.email=str(data.email).lower()
    if obj.is_active!=data.is_active or data.password:obj.token_version=(obj.token_version or 0)+1
    obj.is_active=data.is_active
    if data.password:obj.password_hash=passwords.hash(data.password)
    try:db.flush()
    except IntegrityError:db.rollback();raise HTTPException(409,'Email already registered')
    p=db.get(StudentProfile,obj.id)
    if not p:p=StudentProfile(student_id=obj.id,school_id=obj.school_id);db.add(p)
    for k in PROFILE_FIELDS:setattr(p,k,getattr(data,k) if k!='guardian_email' else str(data.guardian_email or ''))
    p.admission_no=data.admission_no.strip().upper()
    if commit:save(db)
    return student_view(obj,p)

@router.post('/students',status_code=201)
def create_student(data:StudentAdmissionInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    if not data.password:raise HTTPException(422,'Initial password required')
    section=owned(db,SchoolSection,data.section_id,user.school_id)
    owned(db,AcademicYear,data.academic_year_id,user.school_id)
    if section.academic_year_id!=data.academic_year_id:raise HTTPException(422,'Section does not belong to selected academic year')
    roll=data.roll_no.strip().upper()
    if not roll:raise HTTPException(422,'Roll number required')
    obj=User(school_id=user.school_id,role='student',token_version=0,is_active=data.is_active);db.add(obj)
    result=apply_student(db,obj,data,commit=False)
    db.add(StudentEnrollment(school_id=user.school_id,student_id=obj.id,academic_year_id=data.academic_year_id,section_id=section.id,roll_no=roll))
    save(db)
    return result

@router.put('/students/{identifier}')
def edit_student(identifier:int,data:StudentInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);return apply_student(db,student_account(db,identifier,user.school_id),data)

@router.get('/student-enrollments')
def list_student_enrollments(q:str='',page:int=1,year:int|None=None,section:int|None=None,student_id:int|None=None,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user)
    stmt=select(StudentEnrollment,User.full_name,AcademicYear.name,SchoolSection.grade,SchoolSection.section).join(User,User.id==StudentEnrollment.student_id).join(AcademicYear,AcademicYear.id==StudentEnrollment.academic_year_id).join(SchoolSection,SchoolSection.id==StudentEnrollment.section_id).where(StudentEnrollment.school_id==user.school_id)
    if q:stmt=stmt.where(or_(User.full_name.ilike('%'+q+'%'),StudentEnrollment.roll_no.ilike('%'+q+'%')))
    if year:stmt=stmt.where(StudentEnrollment.academic_year_id==year)
    if section:stmt=stmt.where(StudentEnrollment.section_id==section)
    if student_id:stmt=stmt.where(StudentEnrollment.student_id==student_id)
    total=db.scalar(select(func.count()).select_from(stmt.subquery()))
    return {'total':total,'items':[dict(id=e.id,student_id=e.student_id,section_id=e.section_id,academic_year_id=e.academic_year_id,roll_no=e.roll_no,full_name=n,year=y,section=f'{g}{s}') for e,n,y,g,s in db.execute(stmt.order_by(AcademicYear.start_date.desc(),User.full_name,StudentEnrollment.id).offset(max(0,page-1)*15).limit(15))]}

@router.get('/student-enrollments/{identifier}')
def get_student_enrollment(identifier:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);e=owned(db,StudentEnrollment,identifier,user.school_id);return dict(id=e.id,student_id=e.student_id,section_id=e.section_id,academic_year_id=e.academic_year_id,roll_no=e.roll_no)

def apply_enrollment(db,e,data,school_id):
    s=owned(db,SchoolSection,data.section_id,school_id);student_account(db,data.student_id,school_id)
    if not data.roll_no.strip():raise HTTPException(422,'Roll number required')
    if e.id is not None and (e.student_id!=data.student_id or e.academic_year_id!=s.academic_year_id):raise HTTPException(422,'Create a new enrollment for a different student or academic year')
    e.student_id=data.student_id;e.section_id=s.id;e.academic_year_id=s.academic_year_id;e.roll_no=data.roll_no.strip().upper();save(db);return {'id':e.id}

@router.post('/student-enrollments',status_code=201)
def create_student_enrollment(data:EnrollmentInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);e=StudentEnrollment(school_id=user.school_id);db.add(e)
    # Prevent premature flush of the incomplete row during ownership checks.
    with db.no_autoflush:return apply_enrollment(db,e,data,user.school_id)

@router.put('/student-enrollments/{identifier}')
def edit_student_enrollment(identifier:int,data:EnrollmentInput,user:User=Depends(current_user),db:Session=Depends(get_db)):
    admin(user);return apply_enrollment(db,owned(db,StudentEnrollment,identifier,user.school_id),data,user.school_id)
