import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "전통주 안주 레시피",
  description: "전통주에 어울리는 안주 레시피를 공유하고, 안주 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 안주 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
