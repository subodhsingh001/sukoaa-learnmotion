import Staff from '../../staff-manager';
export default async function Screen({params}:{params:Promise<{kind:string}>}){return <Staff kind={(await params).kind}/>}
