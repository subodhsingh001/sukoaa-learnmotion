"use client";
import { createContext, useContext, useEffect, useState, useCallback, useRef } from "react";
import { api, ApiError, getToken, logout as clearToken } from "@/lib/learning-api";
export type Role = "student" | "teacher" | "admin" | "super_admin";
export type Account = { id:number; name:string; email:string; role:Role; school_id:number; is_active?:boolean };
type AuthState = { user:Account|null; loading:boolean; error:string|null; refresh:()=>Promise<void>; signOut:()=>Promise<void> };
const AuthContext = createContext<AuthState | null>(null);
export function AuthProvider({children}:{children:React.ReactNode}) {
 const [user,setUser] = useState<Account|null>(null);
 const [loading,setLoading] = useState(true);
 const [error,setError] = useState<string|null>(null);
 const pending = useRef<Promise<void>|null>(null);
 const refresh = useCallback(() => {
  if (pending.current) return pending.current;
  const token = getToken();
  if (!token) { setUser(null); setError(null); setLoading(false); return Promise.resolve(); }
  setLoading(true); setError(null);
  const task = (async () => {
   try { const account = await api<Account>("/me"); if(getToken()===token) setUser(account); }
   catch (e) {
    if (e instanceof ApiError && e.status===401) { if(!getToken() || getToken()===token) { clearToken(); setUser(null); } }
    else if(getToken()===token) setError(e instanceof Error ? e.message : "Unable to check session");
   } finally { setLoading(false); pending.current=null; }
  })();
  pending.current=task; return task;
 },[]);
 useEffect(()=>{void refresh();},[refresh]);
 const signOut=async()=>{try { if(getToken()) await api("/auth/logout",{method:"POST"}); } catch {} finally {clearToken();setUser(null);} };
 return <AuthContext.Provider value={{user,loading,error,refresh,signOut}}>{children}</AuthContext.Provider>;
}
export function useAuth(){const value=useContext(AuthContext);if(!value)throw new Error("AuthProvider missing");return value;}
