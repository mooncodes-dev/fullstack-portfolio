import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수의사의 자기소개 페이지",
  description: "여러 수의사의 진료 기록과 반려동물 건강 정보를 한곳에 모으고, 동물 이름으로 기록을 검색할 수 있다. 관리자가 기록을 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
